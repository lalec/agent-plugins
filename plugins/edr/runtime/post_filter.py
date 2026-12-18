"""What a nightly post holds: only findings that need the owner tonight.

Held back:
- a `benign` finding `explain` proved is the owner's own Claude session;
- a `benign` finding a post already showed in the last REMIND_DAYS.
Always shown: critical findings, and a finding that is not `benign` until the
owner answers it. A post that failed to send told nobody anything. On the
weekly reminder every open finding is shown, proven ones included, so they
can be accepted in one reply.
"""
from __future__ import annotations

from typing import Any

import alerts
import explain

REMIND_DAYS = 7


def to_show(batch: dict[str, Any], remind: bool = False) -> tuple[set[int], dict[int, Any]]:
    """(numbers to post tonight, {n: proofs} for findings explain kept quiet)."""
    quiet = explain.quiet(batch)
    if remind:
        return alerts.numbers(batch), quiet
    told, answered = _history(batch)
    show = set()
    for f in batch.get("findings") or []:
        n, sigs = alerts._n(f), set(alerts.sigs(f))
        if n is None or n in quiet:
            continue
        if f.get("severity") == "critical" \
                or (f.get("verdict") != "benign" and not sigs <= answered) \
                or not sigs <= told:
            show.add(n)
    return show, quiet


def _history(batch: dict[str, Any]) -> tuple[set[str], set[str]]:
    """(sigs a sent post showed, sigs the owner answered) in the REMIND_DAYS before this batch."""
    floor = alerts.parse_ts(batch["ts"]) - REMIND_DAYS * 86400
    told: set[str] = set()
    answered: set[str] = set()
    for ts in alerts.list_ts():
        if ts >= batch["ts"] or alerts.parse_ts(ts) < floor:
            continue
        prior = alerts.load(ts) or {}
        shown, answers = prior.get("shown"), prior.get("answers") or {}
        for f in prior.get("findings") or []:
            n = alerts._n(f)
            if prior.get("posted") and (shown is None or n in shown):
                told |= set(alerts.sigs(f))
            if str(n) in answers:
                answered |= set(alerts.sigs(f))
    return told, answered
