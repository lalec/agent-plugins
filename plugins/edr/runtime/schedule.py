"""Nightly unattended scan — what the launchd job runs, and its run records.

`run` owns the "silence means clean" guarantee: every way a run can die ends
in a posted `scan incomplete` line (when Discord is configured) and a run
record that the next interactive `/edr:macos` surfaces. The launchd plist and
shim live in `launchd_job.py`.

CLI: `edr schedule install | uninstall | status | run`
"""
from __future__ import annotations

import json
import os
import re
import shutil
import socket
import subprocess
import sys
import time
from datetime import date
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).parent.resolve()))

import alerts  # noqa: E402
import coverage  # noqa: E402
import health  # noqa: E402
import launchd_job  # noqa: E402
import ledger  # noqa: E402
import notify  # noqa: E402
import paths  # noqa: E402
import pending  # noqa: E402
from collectors._base import read_json, write_json  # noqa: E402

CLAUDE_TIMEOUT = 3 * 3600
NETWORK_SETTLE_SEC = 90  # a calendar job fires the second the Mac wakes; DNS and TLS need a moment
KEEP_RUNS = 14
LIMIT_RE = re.compile(r"hit your (session|weekly|opus|sonnet)?\s*limit|usage limit reached", re.I)
FAIL_SUBTYPES = {"error_max_budget_usd", "error_max_turns", "error_during_execution"}
# Per-user install dirs of the claude CLI; the plist's PATH holds only system dirs.
USER_CLAUDE_DIRS = ("~/.local/bin", "~/.claude/local")


def cfg() -> dict[str, Any]:
    raw = paths.load_config().get("schedule") or {}
    return {"at": str(raw.get("at") or "22:00"), "model": str(raw.get("model") or "opus"),
            "budget_usd": float(raw.get("budget_usd") or 2),
            "reply_window": pending.secs(str(raw.get("reply_window") or "20m"))}


def run() -> int:
    os.environ["EDR_HEADLESS"] = "1"
    paths.ensure()
    start = time.time()
    conf = cfg()
    notify.log(f"run start (model={conf['model']}, budget={conf['budget_usd']})")
    _wait_for_network()
    try:
        pending.drain()  # replies that arrived since last run; root actions stay queued
    except Exception as e:  # never let the drain stop the scan
        notify.log(f"pre-drain failed: {type(e).__name__}: {e}")

    _intel_sync()
    ended, reason, data = _scan(conf)
    batch = alerts.since(start)
    if ended == "ok" and batch is None:
        ended, reason = "incomplete", "no alerts file written"
    findings = len(batch.get("findings") or []) if batch else 0

    posted = False
    if notify.configured():
        shows_coverage = False  # a batch or heartbeat post carries the coverage lines
        if ended != "ok":
            posted = bool(notify.post(f"⚠️ edr · scan incomplete · {reason}"))
        elif findings:
            posted = shows_coverage = bool(alerts.post_batch(batch, remind=date.today().weekday() == 6))
            if posted:
                pending.drain(wait=conf["reply_window"])
        elif _heartbeat_due():
            posted = shows_coverage = bool(notify.post("\n".join(
                [f"🟢 edr · {_clean_streak() + 1} nights clean"] + coverage.lines())))
        for warning in (coverage.gap_warning(), coverage.intel_warning()):
            if warning and not shows_coverage:  # a batch or heartbeat post already carries both
                notify.post(warning)
        try:
            for line in health.warnings(start):
                notify.post(line)
        except Exception as e:  # never let a health line cost the run record
            notify.log(f"health check failed: {type(e).__name__}: {e}")

    _append_run({"ts": time.strftime(alerts.TS_FORMAT, time.gmtime(start)), "ended": ended,
                 "reason": reason, "cost_usd": data.get("total_cost_usd"),
                 "turns": data.get("num_turns"), "findings": findings, "shown": _shown(batch),
                 "posted": posted, "seen": False})
    summary = f"run end: {ended} {reason} findings={findings} posted={posted}".replace("  ", " ")
    notify.log(summary)
    if sys.stdout.isatty():
        print(summary)  # a hand-run should say what happened; launchd already gets the log
    return 0 if ended == "ok" else 1


def _wait_for_network(timeout: int = NETWORK_SETTLE_SEC) -> None:
    """Block until a public name resolves, or give up after `timeout` and log it."""
    deadline = time.time() + timeout
    while time.time() < deadline:
        try:
            socket.getaddrinfo("discord.com", 443)
            return
        except OSError:
            time.sleep(5)
    notify.log(f"network did not settle within {timeout}s; continuing")


def _intel_sync() -> None:
    """Refresh IOC feeds; a failure is logged, never fatal."""
    try:
        proc = subprocess.run([sys.executable, str(paths.RUNTIME_DIR / "intel" / "sync.py")],
                              capture_output=True, text=True, timeout=600)
        notify.log(f"intel-sync rc={proc.returncode}: {(proc.stdout or proc.stderr).strip().splitlines()[-1:]}")
    except (subprocess.TimeoutExpired, OSError) as e:
        notify.log(f"intel-sync failed: {e}")


def _scan(conf: dict[str, Any]) -> tuple[str, str, dict[str, Any]]:
    """(ended, reason, result json) for one headless `claude -p /edr:macos headless`."""
    claude = find_claude()
    if not claude:
        return "incomplete", "claude not on PATH", {}
    cmd = [claude, "-p", "/edr:macos headless", "--model", conf["model"], "--output-format", "json",
           "--max-budget-usd", str(conf["budget_usd"]), "--permission-mode", "bypassPermissions",
           "--settings", '{"askUserQuestionTimeout":"60s"}']
    try:
        proc = subprocess.run(cmd, capture_output=True, text=True, timeout=CLAUDE_TIMEOUT,
                              cwd=str(Path.home()))
    except subprocess.TimeoutExpired:
        return "incomplete", f"timed out after {CLAUDE_TIMEOUT // 3600}h", {}
    except OSError as e:
        return "incomplete", f"could not start claude: {e}", {}
    try:
        data = json.loads(proc.stdout)
        data = data if isinstance(data, dict) else {}
    except ValueError:
        data = {}
    text = str(data.get("result", "")) + proc.stdout[-2000:] + proc.stderr[-2000:]
    if LIMIT_RE.search(text):
        return "limit", "usage limit reached", data
    if data.get("subtype") in FAIL_SUBTYPES:
        return "incomplete", f"{data['subtype']} after {data.get('num_turns')} turns", data
    if proc.returncode != 0 or data.get("is_error"):
        return "incomplete", f"claude exit {proc.returncode}: {proc.stderr.strip()[-200:]}", data
    return "ok", "", data


def find_claude() -> str | None:
    """`claude` on PATH, else in a per-user install dir launchd's PATH leaves out."""
    extra = [os.path.expanduser(d) for d in USER_CLAUDE_DIRS]
    return shutil.which("claude", path=os.pathsep.join([os.environ.get("PATH", ""), *extra]))


def status() -> int:
    print(json.dumps({"loaded": launchd_job.loaded(), "plist": str(launchd_job.PLIST),
                      "plist_exists": launchd_job.PLIST.exists(), "at": cfg()["at"],
                      "notify": notify.why_not() or "configured",
                      "queued_root_actions": len(ledger.queued()),
                      "recent_runs": _runs()[-3:]}, indent=2))
    return 0


def _shown(batch: dict[str, Any] | None) -> int:
    """How many findings tonight's post held."""
    return len((alerts.load(batch["ts"]) or {}).get("shown") or []) if batch else 0


def _runs() -> list[dict[str, Any]]:
    st = read_json(paths.SCHEDULE_STATE, default={}) or {}
    return list(st.get("runs") or [])


def _append_run(record: dict[str, Any]) -> None:
    write_json(paths.SCHEDULE_STATE, {"runs": (_runs() + [record])[-KEEP_RUNS:]})


def _clean_streak() -> int:
    n = 0
    for r in reversed(_runs()):
        if r.get("ended") != "ok" or r.get("findings"):
            break
        n += 1
    return n


def _heartbeat_due() -> bool:
    hb = (paths.load_config().get("notify") or {}).get("heartbeat", "weekly")
    return hb == "weekly" and date.today().weekday() == 6


def main(argv: list[str]) -> int:
    cmd = argv[0] if argv else "status"
    if cmd == "install":
        return launchd_job.install(cfg()["at"], notify.why_not() or "configured")
    if cmd == "uninstall":
        return launchd_job.uninstall()
    if cmd == "status":
        return status()
    if cmd == "run":
        return run()
    print("usage: edr schedule install | uninstall | status | run")
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
