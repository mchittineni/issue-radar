"""Classify each issue and compute the headline numbers."""

from __future__ import annotations

from collections import Counter
from dataclasses import dataclass
from datetime import datetime, timedelta
from statistics import median
from typing import Any


@dataclass(frozen=True)
class Status:
    key: str
    emoji: str
    label: str
    meaning: str


STATUS_ORDER = (
    Status("awaiting_you", "🗨️", "Awaiting you", "The latest comment is from someone else."),
    Status("fix_merged", "🔀", "Fix merged", "A linked pull request was merged; the issue is still open."),
    Status("fix_in_progress", "🔧", "Fix in progress", "A linked pull request is open."),
    Status("stale", "💤", "Stale", "No activity for longer than the stale threshold."),
    Status("in_discussion", "💬", "Waiting on maintainers", "Someone replied; the latest word is yours."),
    Status("triaged", "🏷️", "Triaged", "Labelled or assigned, but no human reply yet."),
    Status("no_response", "⏳", "No response yet", "Nobody has replied, labelled, or assigned it."),
    Status("resolved", "✅", "Resolved", "Closed as completed."),
    Status("not_planned", "🚫", "Not planned", "Closed as not planned."),
    Status("duplicate", "♊", "Duplicate", "Closed as a duplicate."),
    Status("closed", "☑️", "Closed", "Closed without a reason."),
)
STATUSES = {s.key: s for s in STATUS_ORDER}
CLOSED_REASONS = {"completed": "resolved", "not_planned": "not_planned", "duplicate": "duplicate"}


def parse_time(stamp: str) -> datetime:
    """Parse a GitHub ISO-8601 timestamp."""
    return datetime.fromisoformat(stamp.replace("Z", "+00:00"))


def is_me(login: str | None, me: str) -> bool:
    return bool(login) and login.lower() == me.lower()


def classify(issue: dict[str, Any], me: str, now: datetime, stale_days: int) -> Status:
    """The single status that best describes where an issue stands."""
    if issue["state"] == "closed":
        return STATUSES[CLOSED_REASONS.get(issue.get("state_reason") or "", "closed")]

    last = issue.get("last_comment")
    if last and not last["bot"] and not is_me(last["author"], me):
        return STATUSES["awaiting_you"]

    pr_states = {pr["state"] for pr in issue.get("linked_prs", [])}
    if "MERGED" in pr_states:
        return STATUSES["fix_merged"]
    if "OPEN" in pr_states:
        return STATUSES["fix_in_progress"]
    if now - parse_time(issue["updated_at"]) > timedelta(days=stale_days):
        return STATUSES["stale"]
    if issue.get("first_response"):
        return STATUSES["in_discussion"]
    if issue.get("labels") or issue.get("assignees"):
        return STATUSES["triaged"]
    return STATUSES["no_response"]


def responded(issue: dict[str, Any]) -> bool:
    """Did a maintainer engage at all: a human reply, an assignee, a linked PR, or a close?"""
    return bool(
        issue.get("first_response")
        or issue.get("assignees")
        or issue.get("linked_prs")
        or issue["state"] == "closed"
    )


def format_duration(delta: timedelta | None) -> str:
    """A short human duration such as ``5 h``, ``3 d`` or ``2 wk``."""
    if delta is None:
        return "—"
    hours = delta.total_seconds() / 3600
    if hours < 1:
        return "< 1 h"
    if hours < 48:
        return f"{round(hours)} h"
    days = hours / 24
    if days < 14:
        return f"{round(days)} d"
    return f"{round(days / 7)} wk"


def _median_delta(deltas: list[timedelta]) -> timedelta | None:
    return timedelta(seconds=median(d.total_seconds() for d in deltas)) if deltas else None


def summarize(issues: list[dict[str, Any]], me: str, now: datetime, stale_days: int) -> dict[str, Any]:
    """Headline numbers for the whole set of issues."""
    statuses = {i["key"]: classify(i, me, now, stale_days) for i in issues}
    counts = Counter(s.key for s in statuses.values())
    first_reply = [
        parse_time(i["first_response"]["at"]) - parse_time(i["created_at"])
        for i in issues
        if i.get("first_response")
    ]
    to_close = [
        parse_time(i["closed_at"]) - parse_time(i["created_at"])
        for i in issues
        if i["state"] == "closed" and i.get("closed_at")
    ]
    total = len(issues)
    engaged = sum(responded(i) for i in issues)
    return {
        "total": total,
        "open": sum(i["state"] == "open" for i in issues),
        "closed": sum(i["state"] == "closed" for i in issues),
        "projects": len({i["repo"] for i in issues}),
        "counts": counts,
        "statuses": statuses,
        "response_rate": round(100 * engaged / total) if total else 0,
        "median_first_reply": _median_delta(first_reply),
        "median_time_to_close": _median_delta(to_close),
    }
