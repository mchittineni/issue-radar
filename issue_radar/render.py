"""Render the report that lives between the markers in README.md."""

from __future__ import annotations

from collections import defaultdict
from datetime import datetime, timedelta
from pathlib import Path
from typing import Any
from urllib.parse import quote

from issue_radar.config import Config
from issue_radar.status import STATUS_ORDER, format_duration, parse_time, responded, summarize

START = "<!-- START_ISSUE_RADAR -->"
END = "<!-- END_ISSUE_RADAR -->"
# The stat badges sit inline in the README header, on the same line as the static badges.
BADGES_START = "<!-- START_ISSUE_RADAR_BADGES -->"
BADGES_END = "<!-- END_ISSUE_RADAR_BADGES -->"
TITLE_LIMIT = 90
RECENT_LIMIT = 40


def escape(text: str, limit: int | None = None) -> str:
    """Make free text safe inside a Markdown table cell."""
    text = " ".join(text.split())
    if limit and len(text) > limit:
        text = text[: limit - 1].rstrip() + "…"
    return text.replace("\\", "\\\\").replace("|", "\\|").replace("<", "&lt;").replace(">", "&gt;")


def day(stamp: str | None) -> str:
    return stamp[:10] if stamp else "—"


def badge(label: str, message: str, color: str) -> str:
    def part(text: str) -> str:
        return quote(text.replace("-", "--").replace("_", "__"), safe="")

    return f"![{label}](https://img.shields.io/badge/{part(label)}-{part(message)}-{color}?style=flat-square)"


def _issue_link(issue: dict[str, Any]) -> str:
    return f"[#{issue['number']}]({issue['url']}) {escape(issue['title'], TITLE_LIMIT)}"


def _labels(labels: list[str]) -> str:
    shown = " ".join(f"`{escape(x, 24)}`" for x in labels[:3])
    extra = len(labels) - 3
    return f"{shown} +{extra}" if extra > 0 else shown or "—"


def _glance(stats: dict[str, Any]) -> list[str]:
    c = stats["counts"]
    return [
        "## 📊 At a glance",
        "",
        "| 📝 Raised | 🟢 Open | ✅ Resolved | 🚫 Not planned | 🗨️ Awaiting you"
        " | 💬 Response rate | ⏱️ Median first reply | 🏁 Median time to close | 📦 Projects |",
        "|:--:|:--:|:--:|:--:|:--:|:--:|:--:|:--:|:--:|",
        f"| **{stats['total']}** | **{stats['open']}** | **{c['resolved']}**"
        f" | **{c['not_planned'] + c['duplicate']}** | **{c['awaiting_you']}**"
        f" | **{stats['response_rate']}%** | **{format_duration(stats['median_first_reply'])}**"
        f" | **{format_duration(stats['median_time_to_close'])}** | **{stats['projects']}** |",
        "",
        "<sub>Response rate counts an issue as answered once a person other than you replies,"
        " it is assigned, a pull request is linked, or it is closed.</sub>",
    ]


def _recent(activity: list[dict[str, Any]], now: datetime, days: int, since: str) -> list[str]:
    cutoff = now - timedelta(days=days)
    recent = [e for e in activity if parse_time(e["at"]) >= cutoff][:RECENT_LIMIT]
    lines = [
        "## 🔔 Recent activity",
        "",
        f"<sub>Changes detected in the last {days} days, newest first.</sub>",
        "",
    ]
    if not recent:
        lines.append(f"_Nothing new in the last {days} days. Tracking since {day(since)}._")
        return lines
    lines += ["| Detected | Project | Issue | What changed |", "|---|---|---|---|"]
    for e in recent:
        lines.append(
            f"| {day(e['at'])} | {escape(e['repo'])} | {_issue_link(e)} | {e['emoji']} {escape(e['detail'])} |"
        )
    return lines


def _awaiting(issues: list[dict[str, Any]], stats: dict[str, Any]) -> list[str]:
    waiting = [i for i in issues if stats["statuses"][i["key"]].key == "awaiting_you"]
    waiting.sort(key=lambda i: i["last_comment"]["at"], reverse=True)
    lines = [
        "## 🙋 Needs your reply",
        "",
        "<sub>Open issues whose latest comment is from someone else.</sub>",
        "",
    ]
    if not waiting:
        lines.append("_You are not holding anything up._ 🎉")
        return lines
    for i in waiting:
        last = i["last_comment"]
        lines.append(
            f"- **{escape(i['repo'])}** {_issue_link(i)} · [latest comment]({last['url']})"
            f" from **{escape(last['author'])}** on {day(last['at'])}"
        )
    return lines


def _by_repo(issues: list[dict[str, Any]]) -> dict[str, list[dict[str, Any]]]:
    groups: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for issue in issues:
        groups[issue["repo"]].append(issue)
    return dict(sort_projects(groups.items()))


def sort_projects(groups) -> list[tuple[str, list[dict[str, Any]]]]:
    """Most open issues first; ties go to most raised, then most recent activity, then name."""
    ordered = sorted(groups, key=lambda kv: kv[0].lower())
    ordered.sort(key=lambda kv: max(i["updated_at"] for i in kv[1]), reverse=True)
    ordered.sort(key=lambda kv: (sum(i["state"] == "open" for i in kv[1]), len(kv[1])), reverse=True)
    return ordered


def _projects(groups: dict, repos: dict, stats: dict) -> list[str]:
    lines = [
        "## 📦 By project",
        "",
        "<sub>Most open issues first. 🗄️ marks an archived repository.</sub>",
        "",
        "| Project | ⭐ | Raised | 🟢 Open | ✅ Resolved | 🚫 Not planned | 💬 Answered | Last activity |",
        "|---|--:|--:|--:|--:|--:|--:|---|",
    ]
    for name, items in groups.items():
        meta = repos.get(name, {})
        keys = [stats["statuses"][i["key"]].key for i in items]
        archived = " 🗄️" if meta.get("archived") else ""
        url = meta.get("url", f"https://github.com/{name}")
        lines.append(
            f"| [{escape(name)}]({url}){archived} | {meta.get('stars', 0):,} | {len(items)}"
            f" | {sum(i['state'] == 'open' for i in items)} | {keys.count('resolved')}"
            f" | {keys.count('not_planned') + keys.count('duplicate')}"
            f" | {sum(responded(i) for i in items)}/{len(items)}"
            f" | {day(max(i['updated_at'] for i in items))} |"
        )
    return lines


def _every_issue(groups: dict, stats: dict) -> list[str]:
    lines = [
        "## 📂 Every issue",
        "",
        "<sub>Most open issues first. Open a project to see each issue you raised there.</sub>",
        "",
    ]
    for name, items in groups.items():
        open_count = sum(i["state"] == "open" for i in items)
        ordered = sorted(items, key=lambda i: (i["state"] != "open", -i["number"]))
        lines += [
            "<details>",
            f"<summary>📦 <strong>{escape(name)}</strong> · {len(items)} raised · {open_count} open</summary>",
            "",
            "| Status | Issue | 💬 | Opened | Updated | Labels |",
            "|---|---|--:|---|---|---|",
        ]
        for i in ordered:
            s = stats["statuses"][i["key"]]
            lines.append(
                f"| {s.emoji} {s.label} | {_issue_link(i)} | {i['comments']}"
                f" | {day(i['created_at'])} | {day(i['updated_at'])} | {_labels(i['labels'])} |"
            )
        lines += ["", "</details>", ""]
    return lines


def _legend() -> list[str]:
    lines = ["## 🧭 Status legend", "", "| Status | Meaning |", "|---|---|"]
    lines += [f"| {s.emoji} {s.label} | {s.meaning} |" for s in STATUS_ORDER]
    return lines


def render_report(
    snapshot: dict[str, Any], activity: list[dict[str, Any]], config: Config, now: datetime
) -> str:
    """The full generated block, markers included."""
    issues = snapshot["issues"]
    stats = summarize(issues, config.user, now, config.stale_days)
    groups = _by_repo(issues)
    changed = snapshot.get("changed_at", "")
    lines = [
        START,
        "**Jump to** · [📊 Glance](#-at-a-glance) · [🔔 Activity](#-recent-activity)"
        " · [🙋 Needs your reply](#-needs-your-reply) · [📦 Projects](#-by-project)"
        " · [📂 Every issue](#-every-issue) · [🧭 Legend](#-status-legend)",
        "",
    ]
    if not issues:
        lines += ["_No issues found on public repositories owned by others yet._", "", END]
        return "\n".join(lines)

    for section in (
        _glance(stats),
        _recent(activity, now, config.recent_days, snapshot.get("tracking_since", changed)),
        _awaiting(issues, stats),
        _projects(groups, snapshot["repositories"], stats),
        _every_issue(groups, stats),
        _legend(),
    ):
        lines += [*section, ""]
    lines += [
        f"<sub>Search: <code>{escape(snapshot.get('query', ''))}</code> · stale after"
        f" {config.stale_days} days · generated by <code>python -m issue_radar</code>.</sub>",
        END,
    ]
    return "\n".join(lines)


def render_badges(snapshot: dict[str, Any], config: Config, now: datetime) -> str:
    """The inline stat badges for the README header, markers included."""
    stats = summarize(snapshot["issues"], config.user, now, config.stale_days)
    changed = snapshot.get("changed_at", "")
    badges = [
        badge("Last change", changed[:16].replace("T", " ") + " UTC", "blue"),
        badge("Issues raised", str(stats["total"]), "6f42c1"),
        badge("Open", str(stats["open"]), "2ea44f"),
        badge("Projects", str(stats["projects"]), "f1c40f"),
    ]
    return BADGES_START + " ".join(badges) + BADGES_END


def replace_block(text: str, block: str, start: str = START, end: str = END) -> str:
    """Swap the generated block inside ``text``; both markers must be present once."""
    if text.count(start) != 1 or text.count(end) != 1:
        raise ValueError(f"README must contain {start} and {end} exactly once")
    head, rest = text.split(start, 1)
    _, tail = rest.split(end, 1)
    return head + block + tail


def update_readme(path: Path, block: str, badges: str | None = None) -> bool:
    """Write the report (and the header badges, if given) into ``path``; return whether it changed."""
    text = path.read_text(encoding="utf-8")
    updated = replace_block(text, block)
    if badges is not None:
        updated = replace_block(updated, badges, BADGES_START, BADGES_END)
    if updated == text:
        return False
    path.write_text(updated, encoding="utf-8")
    return True
