"""Past-run errors are grouped, and a repeating silent error is posted once, not nightly."""
from __future__ import annotations

import time

import pytest

import health
import paths

DAY = 86400


def _line(at: float, msg: str) -> str:
    return f"{time.strftime('%Y-%m-%dT%H:%M:%S', time.localtime(at))} notify: {msg}\n"


@pytest.fixture
def log(monkeypatch, tmp_path):
    monkeypatch.setattr(paths, "LAUNCHD_LOG", tmp_path / "launchd.log")
    monkeypatch.setattr(paths, "NOTIFY_STATE", tmp_path / "notify.json")
    monkeypatch.setattr(paths, "PENDING_DIR", tmp_path / "pending_changes")

    def write(*rows: tuple[float, str]) -> None:
        paths.LAUNCHD_LOG.write_text("".join(_line(at, msg) for at, msg in rows))
    return write


def test_groups_same_error_across_nights(log):
    now = time.time()
    log(*[(now - d * DAY, f"GET /channels/{d}1 failed after 3 attempts: TLS") for d in range(4)],
        (now, "intel-sync rc=0: ['[sync] feeds: 4, failed: none']"),
        (now, "run start (model=opus, budget=2.0)"))
    rows = health.problems()
    assert len(rows) == 1 and rows[0]["count"] == 4 and rows[0]["repeating"]


def _night(at: float, *msgs: str) -> list[tuple[float, str]]:
    return [(at, "run start (model=opus, budget=2.0)"), *[(at + 60, m) for m in msgs], (at + 120, "run end: ok findings=0")]


def test_one_clean_run_clears_a_repeating_error(log):
    now = time.time()
    failing = [row for d in (4, 3, 2) for row in _night(now - d * DAY, "GET /x failed")]
    log(*failing)
    assert health.problems()[0]["repeating"]
    log(*failing, *_night(now - DAY))
    assert not health.problems()[0]["repeating"]


def test_old_and_one_off_errors_are_not_repeating(log):
    now = time.time()
    log((now - 40 * DAY, "x failed"), (now, "z failed"))
    rows = {r["error"]: r for r in health.problems()}
    assert "x failed" not in rows
    assert not rows["z failed"]["repeating"]


def test_error_line_speaks_on_change_only(log):
    now = time.time()
    log(*[(now - d * DAY, "GET /x failed") for d in range(3)])
    assert "×3" in health.warnings(now - 60)[0]
    assert health.warnings(now - 60) == []  # same set next night: no nag
    log()
    assert health.warnings(now) == ["🟢 edr · repeating errors stopped"]


def test_errors_with_their_own_post_are_left_out(log):
    now = time.time()
    log(*[(now - d * DAY, m) for d in range(3) for m in
          ("run end: incomplete claude not on PATH findings=0", "intel-sync rc=1: ['failed: urlhaus']")])
    assert health.warnings(now - 3 * DAY) == []


def test_proposal_line_once_per_change(log):
    (paths.PENDING_DIR / "patches").mkdir(parents=True)
    (paths.PENDING_DIR / "patches" / "a.md").write_text("why")
    (paths.PENDING_DIR / "patches" / "a.patch").write_text("diff")
    assert health.warnings(time.time()) == ["📝 edr · 1 proposed changes waiting, oldest 0 days · review in /edr:macos"]
    assert health.warnings(time.time()) == []
