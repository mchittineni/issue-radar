"""Compare two snapshots and describe what changed on each issue."""

from __future__ import annotations

from typing import Any

from issue_radar.status import is_me

CLOSE_TEXT = {
    "completed": ("✅", "Closed as completed"),
    "not_planned": ("🚫", "Closed as not planned"),
    "duplicate": ("♊", "Closed as a duplicate"),
}


def _event(issue: dict[str, Any], at: str, kind: str, emoji: str, detail: str) -> dict[str, Any]:
    return {
        "at": at,
        "key": issue["key"],
        "repo": issue["repo"],
        "number": issue["number"],
        "title": issue["title"],
        "url": issue["url"],
        "kind": kind,
        "emoji": emoji,
        "detail": detail,
    }


def _plural(n: int, noun: str) -> str:
    return f"{n} {noun}" if n == 1 else f"{n} {noun}s"


def _issue_events(prev: dict[str, Any], cur: dict[str, Any], me: str, at: str) -> list[dict]:
    events = []

    def add(kind: str, emoji: str, detail: str) -> None:
        events.append(_event(cur, at, kind, emoji, detail))

    if prev["state"] != cur["state"]:
        if cur["state"] == "closed":
            emoji, text = CLOSE_TEXT.get(cur.get("state_reason") or "", ("☑️", "Closed"))
            add("closed", emoji, text)
        else:
            add("reopened", "🔁", "Reopened")

    new_comments = cur["comments"] - prev["comments"]
    if new_comments > 0:
        last = cur.get("last_comment") or {}
        author = last.get("author", "someone")
        if is_me(author, me):
            add("comment", "💬", f"{_plural(new_comments, 'new comment')}, latest from you")
        elif last.get("bot"):
            add("comment", "🤖", f"{_plural(new_comments, 'new comment')}, latest from {author}")
        else:
            add("reply", "🗨️", f"{_plural(new_comments, 'new comment')}, latest from {author}")

    added = sorted(set(cur["labels"]) - set(prev["labels"]))
    removed = sorted(set(prev["labels"]) - set(cur["labels"]))
    if added:
        add("labeled", "🏷️", "Labelled " + ", ".join(f"`{x}`" for x in added))
    if removed:
        add("unlabeled", "🏷️", "Label removed: " + ", ".join(f"`{x}`" for x in removed))

    assigned = sorted(set(cur["assignees"]) - set(prev["assignees"]))
    if assigned:
        add("assigned", "👤", "Assigned to " + ", ".join(assigned))

    old_prs = {(p["repo"], p["number"]): p for p in prev.get("linked_prs", [])}
    for pr in cur.get("linked_prs", []):
        ref = f"{pr['repo']}#{pr['number']}"
        before = old_prs.get((pr["repo"], pr["number"]))
        if before is None:
            add("pr_linked", "🔧", f"Linked to pull request {ref}")
        elif before["state"] != pr["state"]:
            if pr["state"] == "MERGED":
                add("pr_merged", "🔀", f"Pull request {ref} merged")
            elif pr["state"] == "CLOSED":
                add("pr_closed", "✖️", f"Pull request {ref} closed without merging")

    if prev["title"] != cur["title"]:
        add("renamed", "✏️", "Title changed")
    if cur.get("locked") and not prev.get("locked"):
        add("locked", "🔒", "Conversation locked")
    return events


def diff(
    old: list[dict[str, Any]] | None, new: list[dict[str, Any]], me: str, at: str
) -> list[dict[str, Any]]:
    """Events describing how ``new`` differs from ``old``.

    With no previous snapshot this is the first run: everything is a baseline, not news.
    """
    if old is None:
        return []
    old_by_key = {i["key"]: i for i in old}
    new_by_key = {i["key"]: i for i in new}
    events: list[dict[str, Any]] = []
    for key, cur in new_by_key.items():
        prev = old_by_key.get(key)
        if prev is None:
            events.append(_event(cur, at, "new", "🆕", "Now tracked"))
        else:
            events.extend(_issue_events(prev, cur, me, at))
    for key in old_by_key.keys() - new_by_key.keys():
        events.append(
            _event(
                old_by_key[key],
                at,
                "gone",
                "👻",
                "No longer found: deleted, transferred, or the repository is no longer public",
            )
        )
    return sorted(events, key=lambda e: (e["repo"].lower(), e["number"]))
