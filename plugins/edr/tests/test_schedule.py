"""The nightly job finds claude when launchd's PATH leaves out its install dir."""
from __future__ import annotations

import os

import schedule


def _fake_claude(dir_):
    dir_.mkdir(parents=True)
    exe = dir_ / "claude"
    exe.write_text("#!/bin/sh\n")
    exe.chmod(0o755)
    return str(exe)


def test_finds_claude_in_user_dir_off_path(tmp_path, monkeypatch):
    monkeypatch.setenv("HOME", str(tmp_path))
    monkeypatch.setenv("PATH", "/usr/bin:/bin")
    exe = _fake_claude(tmp_path / ".local" / "bin")
    assert schedule.find_claude() == exe


def test_path_wins_over_user_dir(tmp_path, monkeypatch):
    monkeypatch.setenv("HOME", str(tmp_path))
    on_path = _fake_claude(tmp_path / "onpath")
    _fake_claude(tmp_path / ".local" / "bin")
    monkeypatch.setenv("PATH", str(tmp_path / "onpath"))
    assert schedule.find_claude() == on_path


def test_none_when_absent(tmp_path, monkeypatch):
    monkeypatch.setenv("HOME", str(tmp_path))
    monkeypatch.setenv("PATH", str(tmp_path / "empty"))
    assert schedule.find_claude() is None
