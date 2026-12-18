"""A proof is a fact code checks: a claude ancestor, or a Claude tool call in the process's folder."""
from __future__ import annotations

import json
import os
import time

import pytest

import explain


def _entry(kind="process", collector="processes", **attrs):
    attrs.setdefault("sample_pid", "10")
    attrs.setdefault("exe", "/opt/tool")
    return {"sig": "s", "floor_severity": "high",
            "evidence": {"collector": collector, "kind": kind, "attrs": attrs}}


@pytest.fixture
def procs(monkeypatch):
    table: dict[int, dict] = {}
    monkeypatch.setattr(explain, "_ps", lambda pid: table.get(pid))
    monkeypatch.setattr(explain, "_cwd", lambda pid: table.get(pid, {}).get("cwd"))
    monkeypatch.setattr(explain, "_is_claude", lambda pid: table.get(pid, {}).get("signed", True))
    return table


def test_etime():
    assert explain._secs("05:03") == 303
    assert explain._secs("2-01:00:00") == 2 * 86400 + 3600


def test_claude_ancestor(procs):
    procs[10] = {"ppid": 9, "start": 0, "argv": ["/opt/tool"]}
    procs[9] = {"ppid": 1, "start": 0, "argv": ["claude", "--x"], "cwd": "/p"}
    assert explain.proof(_entry()) == {"kind": "claude_ancestor", "pid": 9, "cwd": "/p"}


def test_a_program_merely_named_claude_is_no_proof(procs):
    procs[10] = {"ppid": 9, "start": 0, "argv": ["/opt/tool"]}
    procs[9] = {"ppid": 1, "start": 0, "argv": ["/tmp/claude"], "signed": False}
    assert explain.proof(_entry()) is None


def test_listener_must_be_loopback(procs):
    procs[10] = {"ppid": 9, "start": 0, "argv": ["/opt/node"]}
    procs[9] = {"ppid": 1, "start": 0, "argv": ["claude"]}
    exposed = _entry(kind="tcp_listener", collector="network", exe="", pid="10", command="node", loopback_only=False)
    assert explain.proof(exposed) is None
    exposed["evidence"]["attrs"]["loopback_only"] = True
    assert explain.proof(exposed)["kind"] == "claude_ancestor"


@pytest.mark.parametrize("entry", [
    {**_entry(), "change": "flagged"},                         # a command-line rule hit is about what ran
    _entry(kind="cred_file", collector="sensitive_paths"),   # never a quiet kind
    _entry(intel={"feed": "x"}),                               # intel hit always shows
    {**_entry(), "floor_severity": "critical"},
])
def test_never_quiet(procs, entry):
    procs[10] = {"ppid": 9, "start": 0, "argv": ["/opt/tool"]}
    procs[9] = {"ppid": 1, "start": 0, "argv": ["claude"]}
    assert explain.proof(entry) is None


def test_gone_or_reused_pid(procs):
    assert explain.proof(_entry()) is None
    procs[10] = {"ppid": 9, "start": 0, "argv": ["/bin/other"]}
    procs[9] = {"ppid": 1, "start": 0, "argv": ["claude"]}
    assert explain.proof(_entry()) is None


def _transcript(root, cwd, at, tool="Bash"):
    d = root / "proj"
    d.mkdir(parents=True, exist_ok=True)
    rec = {"cwd": cwd, "timestamp": time.strftime("%Y-%m-%dT%H:%M:%S.000Z", time.gmtime(at)),
           "message": {"content": [{"type": "tool_use", "name": tool, "input": {"command": "run"}}]}}
    f = d / "sess.jsonl"
    f.write_text(json.dumps(rec) + "\n")
    os.utime(f, (at, at))
    return f


def test_claude_call_in_folder_just_before_start(procs, tmp_path, monkeypatch):
    monkeypatch.setattr(explain, "PROJECTS", tmp_path)
    start = time.time() - 60
    _transcript(tmp_path, "/w/app", start - 30)
    procs[10] = {"ppid": 1, "start": start, "argv": ["/opt/tool"], "cwd": "/w/app"}
    assert explain.proof(_entry())["kind"] == "claude_call"
    procs[10]["cwd"] = "/w/other"
    assert explain.proof(_entry()) is None
    procs[10].update(cwd="/w/app", start=start + 3600)       # call long before the start
    assert explain.proof(_entry()) is None


def test_quiet_needs_benign_and_every_sig_proven(monkeypatch):
    monkeypatch.setattr(explain, "diff_entries", lambda ts: {"a": {"sig": "a"}, "b": {"sig": "b"}})
    monkeypatch.setattr(explain, "proof", lambda e: {"kind": "k"} if e and e["sig"] == "a" else None)
    batch = {"ts": "t", "findings": [
        {"n": 1, "sigs": ["a"], "verdict": "benign", "severity": "high"},
        {"n": 2, "sigs": ["a", "b"], "verdict": "benign", "severity": "high"},
        {"n": 3, "sigs": ["a"], "verdict": "suspicious", "severity": "high"},
        {"n": 4, "sigs": ["a"], "verdict": "benign", "severity": "critical"}]}
    assert explain.quiet(batch) == {1: [{"sig": "a", "kind": "k"}]}
