"""Health — what went wrong in past runs, so the next run can learn from it.

Reads the job log and run records. A problem line is grouped by its text with
numbers masked, so the same failure on 70 nights is one entry with a count.
An error is still happening when the last finished run (or the run under
way) logged it, so one clean run clears it. `digest()` is what the analyst
reads at run start; `warnings()` speaks on the night a silent error starts
repeating or stops, or the waiting proposals change, like
`coverage.intel_warning`: never silent, never a nightly nag.

CLI: `edr health`
"""
from __future__ import annotations

import json
import re
import sys
import time
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).parent.resolve()))

import paths  # noqa: E402
from collectors._base import read_json  # noqa: E402

WINDOW_DAYS = 30
REPEAT_MIN = 3      # occurrences in the window before an error counts as repeating
PROBLEM_RE = re.compile(r"failed(?!: none)|-> HTTP|run end: (?!ok)|rc=[1-9]|did not settle|skipped post")
LINE_RE = re.compile(r"^(\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d) notify: (.*)$")
# Posted by their own lines: a failed run's "scan incomplete", a feed's "threat lists stale".
POSTED_ELSEWHERE = ("run end:", "intel-sync")


def _lines() -> list[tuple[float, str, str]]:
    """(epoch, timestamp, message) for every log line, in file order."""
    try:
        text = paths.LAUNCHD_LOG.read_text(errors="replace")
    except OSError:
        return []
    out = []
    for raw in text.splitlines():
        m = LINE_RE.match(raw)
        if m:
            out.append((time.mktime(time.strptime(m.group(1), "%Y-%m-%dT%H:%M:%S")), m.group(1), m.group(2)))
    return out


def last_finished_run_start(lines: list[tuple[float, str, str]]) -> float:
    """Start of the latest run that logged its end; 0 when none has."""
    start, finished = 0.0, 0.0
    for at, _, msg in lines:
        if msg.startswith("run start"):
            start = at
        elif msg.startswith("run end:") and start:
            finished = start
    return finished


def problems(active_since: float | None = None, now: float | None = None) -> list[dict[str, Any]]:
    """Problem lines from the last WINDOW_DAYS, grouped; most frequent first.

    `repeating` = REPEAT_MIN or more in the window and logged at or after
    `active_since` (default: the start of the last finished run)."""
    now = now or time.time()
    lines = _lines()
    if active_since is None:
        active_since = last_finished_run_start(lines)
    groups: dict[str, dict[str, Any]] = {}
    for at, stamp, msg in lines:
        if not PROBLEM_RE.search(msg):
            continue
        if now - at > WINDOW_DAYS * 86400:
            continue
        sig = re.sub(r"\d+", "N", msg)[:200]
        g = groups.setdefault(sig, {"error": sig, "count": 0, "first": stamp, "last": stamp, "_at": at})
        g["count"] += 1
        g["first"], g["last"] = min(g["first"], stamp), max(g["last"], stamp)
        g["_at"] = max(g["_at"], at)
    out = sorted(groups.values(), key=lambda g: -g["count"])
    for g in out:
        seen = g.pop("_at")
        g["repeating"] = g["count"] >= REPEAT_MIN and seen >= active_since
    return out


def proposals(now: float | None = None) -> list[dict[str, Any]]:
    """Files waiting under pending_changes/, oldest first."""
    now = now or time.time()
    files = [p for p in paths.PENDING_DIR.rglob("*") if p.is_file()] if paths.PENDING_DIR.is_dir() else []
    rows = [{"path": str(p.relative_to(paths.PENDING_DIR)), "age_days": int((now - p.stat().st_mtime) // 86400)}
            for p in files]
    return sorted(rows, key=lambda r: -r["age_days"])


def digest() -> dict[str, Any]:
    runs = list((read_json(paths.SCHEDULE_STATE, default={}) or {}).get("runs") or [])
    ended: dict[str, int] = {}
    for r in runs:
        ended[str(r.get("ended"))] = ended.get(str(r.get("ended")), 0) + 1
    failing = 0
    for r in reversed(runs):
        if r.get("ended") == "ok":
            break
        failing += 1
    return {"window_days": WINDOW_DAYS, "runs": ended, "failing_in_a_row": failing,
            "last_failure": next((r.get("reason") for r in reversed(runs) if r.get("ended") != "ok"), None),
            "problems": problems(), "proposals": proposals()}


def warnings(run_start: float) -> list[str]:
    """Lines to post at the end of the run that began at `run_start`; each speaks only on change."""
    return [line for line in (_error_line(run_start), _proposal_line()) if line]


def _error_line(run_start: float) -> str | None:
    import notify
    rows = [g for g in problems(active_since=run_start)
            if g["repeating"] and not g["error"].startswith(POSTED_ELSEWHERE)]
    now = sorted(g["error"] for g in rows)
    if now == (notify.state().get("health_repeating") or []):
        return None
    notify.save_state(health_repeating=now)
    if not now:
        return "🟢 edr · repeating errors stopped"
    top = rows[0]
    more = f" · +{len(rows) - 1} more" if len(rows) > 1 else ""
    return f"⚠️ edr · repeating error ×{top['count']} since {top['first'][:10]}: {top['error'][:300]}{more}"


def _proposal_line() -> str | None:
    import notify
    rows = proposals()
    now = sorted(r["path"] for r in rows)
    if now == (notify.state().get("health_proposals") or []):
        return None
    notify.save_state(health_proposals=now)
    if not rows:
        return None  # the user cleared them; nothing to say
    count = len({r["path"].rsplit(".", 1)[0] for r in rows})  # a change and its rationale are one proposal
    return f"📝 edr · {count} proposed changes waiting, oldest {rows[0]['age_days']} days · review in /edr:macos"


if __name__ == "__main__":
    print(json.dumps(digest(), indent=2))
