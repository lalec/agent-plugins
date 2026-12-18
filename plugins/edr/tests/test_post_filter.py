"""A nightly post holds only what needs the owner; a channel reply acts only on what it showed."""
from __future__ import annotations

import pytest

import alerts
import explain
import ledger
import notify
import paths
import pending

NIGHTS = ["20261201T210000Z", "20261202T210000Z", "20261210T210000Z"]


def _f(n, sig, verdict="benign", severity="high"):
    return {"n": n, "sigs": [sig], "verdict": verdict, "severity": severity, "headline": f"h{n}",
            "recommend": "r", "action": None, "narrative": ""}


@pytest.fixture(autouse=True)
def isolated(monkeypatch):
    for p in paths.ALERTS_DIR.glob("*.json"):
        p.unlink()
    paths.NOTIFY_STATE.unlink(missing_ok=True)
    monkeypatch.setattr(notify, "post", lambda text: "m1")
    monkeypatch.setattr(notify, "fetch", lambda after: [])
    monkeypatch.setattr(explain, "quiet", lambda batch: {})


def _night(ts, *findings, remind=False):
    alerts.save({"ts": ts, "findings": list(findings)})
    alerts.post_batch(alerts.load(ts), remind=remind)
    return alerts.load(ts)


def test_told_findings_wait_a_week_critical_never_waits():
    assert _night(NIGHTS[0], _f(1, "a"), _f(2, "c", severity="critical"))["shown"] == [1, 2]
    assert _night(NIGHTS[1], _f(1, "a"), _f(2, "c", severity="critical"), _f(3, "new"))["shown"] == [2, 3]
    assert _night(NIGHTS[2], _f(1, "a"))["shown"] == [1]      # 9 days on: told again


def test_old_posted_batch_counts_as_told():
    alerts.save({"ts": NIGHTS[0], "posted": "m0", "findings": [_f(1, "a")]})
    assert _night(NIGHTS[1], _f(1, "a"))["shown"] == []


def test_quiet_is_held_but_listed_weekly(monkeypatch):
    monkeypatch.setattr(explain, "quiet", lambda batch: {1: [{"sig": "a", "kind": "claude_ancestor"}]})
    b = _night(NIGHTS[0], _f(1, "a"), _f(2, "b", verdict="suspicious"))
    assert b["shown"] == [2] and b["explained"]["1"][0]["kind"] == "claude_ancestor"
    assert _night(NIGHTS[1], _f(1, "a"), _f(2, "b", verdict="suspicious"), remind=True)["shown"] == [1, 2]


def test_broken_filter_shows_everything(monkeypatch):
    monkeypatch.setattr(explain, "quiet", lambda batch: 1 / 0)
    assert _night(NIGHTS[0], _f(1, "a"))["shown"] == [1]


def test_channel_reply_acts_only_on_shown(monkeypatch):
    seen = []
    monkeypatch.setattr(ledger.accept_mod, "accept",
                        lambda sigs, snapshot_ts: seen.extend(sigs) or {"accepted": sigs, "unmatched": []})
    alerts.save({"ts": NIGHTS[0], "shown": [2], "findings": [_f(1, "a"), _f(2, "b")]})
    out: dict = {"acks": [], "executed": [], "queued": []}
    pending._handle(alerts.load(NIGHTS[0]), "0", "discord", "m", out)   # bare 0 = the one shown
    assert seen == ["b"]
    assert alerts.answered(alerts.load(NIGHTS[0]))
    pending._handle(alerts.load(NIGHTS[0]), "1 0", "discord", "m", out)  # not shown: refused
    assert seen == ["b"]
    pending.drain(reply="1 0", batch_ts=NIGHTS[0])                       # chat sees everything
    assert seen == ["b", "a"]


def test_suspicious_repeats_until_answered():
    b = _night(NIGHTS[0], _f(1, "s", verdict="suspicious"))
    assert _night(NIGHTS[1], _f(1, "s", verdict="suspicious"))["shown"] == [1]
    alerts.mark(NIGHTS[1], answers={"1": "skip"})
    assert _night("20261203T210000Z", _f(1, "s", verdict="suspicious"))["shown"] == []
    assert b["shown"] == [1]


def test_a_post_that_failed_told_nobody(monkeypatch):
    monkeypatch.setattr(notify, "post", lambda text: None)
    assert _night(NIGHTS[0], _f(1, "a"))["shown"] == [1]
    assert alerts.unreviewed()[0]["ts"] == NIGHTS[0]           # interactive run still shows it
    monkeypatch.setattr(notify, "post", lambda text: "m2")
    assert _night(NIGHTS[1], _f(1, "a"))["shown"] == [1]


def test_held_on_purpose_is_not_unreviewed():
    alerts.save({"ts": NIGHTS[0], "posted": "m0", "findings": [_f(1, "a")]})
    _night(NIGHTS[1], _f(1, "a"))
    assert alerts.unreviewed() == []
