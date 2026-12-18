"""Explain — prove from outside a finding that the owner's own Claude session made it.

A proof is a fact code checks now, not the analyst's word or a lesson: the
process descends from a running Claude Code CLI (checked by its code signature
against the installed CLI's), or a Claude session's tool call ran
in the process's folder in the minutes before it started. `quiet(batch)` keeps
a finding off the channel only when the analyst called it benign, it is not
critical, and every anomaly in it is a QUIET_KINDS kind with a proof.
Credentials, persistence, Claude's own config, intel hits, command-line rule
hits (`flagged`) and listeners reachable from the network are never quiet.

CLI: `edr explain <sig> [--snapshot <ts>]`
"""
from __future__ import annotations

import fnmatch
import functools
import json
import re
import sys
import time
from datetime import datetime
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).parent.resolve()))

import paths  # noqa: E402
from collectors._base import read_json  # noqa: E402
from collectors._util import run_cmd  # noqa: E402

# Kinds where a wrong "benign" costs least: a running program the next scan sees again.
QUIET_KINDS = {("processes", "process"), ("network", "tcp_listener"), ("network", "udp_listener")}
WINDOW = 180          # seconds from a tool call to the process it started
MAX_DEPTH = 40
PROJECTS = Path("~/.claude/projects").expanduser()


def diff_entries(ts: str) -> dict[str, dict[str, Any]]:
    data = read_json(paths.STATE_DIR / "snapshots" / ts / "diff.json", default={}) or {}
    rows = data.get("anomalies", []) if isinstance(data, dict) else data
    return {r["sig"]: r for r in rows if isinstance(r, dict) and r.get("sig")}


def proof(entry: dict[str, Any] | None) -> dict[str, Any] | None:
    """A checked reason this anomaly is the owner's own Claude session, or None."""
    ev = (entry or {}).get("evidence") or {}
    attrs = ev.get("attrs") or {}
    if (ev.get("collector"), ev.get("kind")) not in QUIET_KINDS or attrs.get("intel") \
            or entry.get("floor_severity") == "critical" or entry.get("change") == "flagged" \
            or (ev.get("kind", "").endswith("_listener") and attrs.get("loopback_only") is not True):
        return None
    pid = next((int(attrs[k]) for k in ("sample_pid", "pid") if str(attrs.get(k, "")).isdigit()), None)
    info = _ps(pid) if pid else None
    if not info or not _same_program(info["argv"], attrs):
        return None  # gone or pid reused: nothing to check against
    return _claude_ancestor(pid) or _claude_call(_cwd(pid), info["start"])


def quiet(batch: dict[str, Any]) -> dict[int, list[dict[str, Any]]]:
    """{n: proofs} for findings that may stay off the channel."""
    entries = diff_entries(batch["ts"])
    out: dict[int, list[dict[str, Any]]] = {}
    for f in batch.get("findings") or []:
        if f.get("verdict") != "benign" or f.get("severity") == "critical":
            continue
        sigs = [s for s in (f.get("sigs") or [f.get("sig")]) if s]
        proofs = [proof(entries.get(s)) for s in sigs]
        if sigs and all(proofs):
            out[int(f["n"])] = [{"sig": s, **p} for s, p in zip(sigs, proofs)]
    return out


def _ps(pid: int) -> dict[str, Any] | None:
    rc, out, _ = run_cmd(["ps", "-o", "ppid=,etime=,command=", "-p", str(pid)], timeout=5)
    parts = out.strip().split(None, 2)
    if rc != 0 or len(parts) < 3 or not parts[0].isdigit():
        return None
    return {"ppid": int(parts[0]), "start": time.time() - _secs(parts[1]), "argv": parts[2].split()}


def _secs(etime: str) -> int:
    """`[[dd-]hh:]mm:ss` → seconds."""
    days, _, rest = etime.rpartition("-")
    total = 0
    for part in rest.split(":"):
        total = total * 60 + int(part)
    return total + int(days or 0) * 86400


def _same_program(argv: list[str], attrs: dict[str, Any]) -> bool:
    """The pid still runs what the evidence named (an interpreter's script counts)."""
    exe = str(attrs.get("exe") or "")
    if exe.startswith(("/", "~")):
        return any(fnmatch.fnmatch(a, str(Path(exe).expanduser())) for a in argv)
    command = str(attrs.get("command") or "")
    return bool(command) and Path(argv[0]).name.startswith(command[:9])  # lsof cuts names at 9


def _cwd(pid: int) -> str | None:
    rc, out, _ = run_cmd(["lsof", "-a", "-p", str(pid), "-d", "cwd", "-Fn"], timeout=5)
    return next((line[1:] for line in out.splitlines() if line.startswith("n")), None) if rc == 0 else None


def _claude_ancestor(pid: int) -> dict[str, Any] | None:
    cur = pid
    for _ in range(MAX_DEPTH):
        info = _ps(cur)
        if not info:
            return None
        if Path(info["argv"][0]).name == "claude" and _is_claude(cur):
            return {"kind": "claude_ancestor", "pid": cur, "cwd": _cwd(cur)}
        if info["ppid"] <= 1:
            return None
        cur = info["ppid"]
    return None


def _is_claude(pid: int) -> bool:
    """The running process carries a valid signature with the installed CLI's identity."""
    want = _claude_identity()
    return bool(want) and run_cmd(["codesign", "--verify", str(pid)], timeout=10)[0] == 0 \
        and _identity(str(pid)) == want


@functools.cache
def _claude_identity() -> tuple[str, str] | None:
    import schedule
    exe = schedule.find_claude()
    return _identity(str(Path(exe).resolve())) if exe else None


def _identity(target: str) -> tuple[str, str] | None:
    """(signing identifier, team id) of a file or running pid; None if unsigned."""
    _, out, err = run_cmd(["codesign", "-dv", "--verbose=2", target], timeout=10)
    ident = re.search(r"^Identifier=(.+)$", out + err, re.M)
    team = re.search(r"^TeamIdentifier=(.+)$", out + err, re.M)
    if not ident or not team or team.group(1).strip() == "not set":
        return None
    return ident.group(1).strip(), team.group(1).strip()


def _claude_call(cwd: str | None, start: float) -> dict[str, Any] | None:
    """A Claude tool call made in `cwd` within WINDOW seconds before `start`."""
    if not cwd or not PROJECTS.is_dir():
        return None
    needle = json.dumps(cwd)[1:-1]
    for f in PROJECTS.glob("**/*.jsonl"):
        st = f.stat()
        if st.st_mtime < start - WINDOW or getattr(st, "st_birthtime", st.st_ctime) > start + 5:
            continue
        with f.open(errors="replace") as fh:
            for line in fh:
                if needle not in line or '"tool_use"' not in line:
                    continue
                hit = _call_in(line, cwd, start)
                if hit:
                    return {"kind": "claude_call", "session": f.stem, "at": hit[0], "tool": hit[1]}
    return None


def _call_in(line: str, cwd: str, start: float) -> tuple[str, str] | None:
    try:
        rec = json.loads(line)
        at = datetime.fromisoformat(str(rec["timestamp"]).replace("Z", "+00:00")).timestamp()
    except (ValueError, KeyError, TypeError):
        return None
    if rec.get("cwd") != cwd or not start - WINDOW <= at <= start + 5:
        return None
    tools = [b.get("name") for b in (rec.get("message") or {}).get("content") or []
             if isinstance(b, dict) and b.get("type") == "tool_use"]
    return (rec["timestamp"], str(tools[0])) if tools else None


def main(argv: list[str]) -> int:
    if not argv:
        print("usage: edr explain <sig> [--snapshot <ts>]")
        return 2
    ts = argv[argv.index("--snapshot") + 1] if "--snapshot" in argv else _latest_snapshot()
    entry = diff_entries(ts).get(argv[0]) if ts else None
    if entry is None:
        print(json.dumps({"sig": argv[0], "proof": None, "why": "sig not in that snapshot's diff"}))
        return 1
    print(json.dumps({"sig": argv[0], "snapshot": ts, "proof": proof(entry)}))
    return 0


def _latest_snapshot() -> str | None:
    root = paths.STATE_DIR / "snapshots"
    dirs = sorted(p.name for p in root.iterdir() if p.is_dir()) if root.is_dir() else []
    return dirs[-1] if dirs else None


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
