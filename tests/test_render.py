import tempfile
import unittest
from datetime import UTC, datetime
from pathlib import Path

from issue_radar.config import Config
from issue_radar.render import (
    BADGES_END,
    BADGES_START,
    END,
    START,
    badge,
    escape,
    render_badges,
    render_report,
    replace_block,
    update_readme,
)
from tests.fixtures import ME, issue

NOW = datetime(2026, 12, 10, tzinfo=UTC)
CONFIG = Config(user=ME)


def snapshot(issues):
    return {
        "user": ME,
        "query": "author:octo-me is:issue",
        "tracking_since": "2026-12-01T00:00:00Z",
        "changed_at": "2026-12-09T08:30:00Z",
        "repositories": {
            "acme/widgets": {
                "url": "https://github.com/acme/widgets",
                "stars": 1200,
                "archived": True,
                "language": "Go",
            }
        },
        "issues": issues,
    }


class RenderTest(unittest.TestCase):
    def test_sections_and_markers(self):
        last = {"author": "maintainer", "bot": False, "at": "2026-12-08T00:00:00Z", "url": "https://c"}
        event = {
            "at": "2026-12-08T00:00:00Z",
            "key": "acme/widgets#7",
            "repo": "acme/widgets",
            "number": 7,
            "title": "Docs link is broken",
            "url": "https://u",
            "kind": "reply",
            "emoji": "🗨️",
            "detail": "1 new comment, latest from maintainer",
        }
        block = render_report(snapshot([issue(comments=1, last_comment=last)]), [event], CONFIG, NOW)
        self.assertTrue(block.startswith(START) and block.endswith(END))
        for heading in (
            "At a glance",
            "Recent activity",
            "Needs your reply",
            "By project",
            "Every issue",
            "Status legend",
        ):
            self.assertIn(heading, block)
        self.assertIn("1 new comment, latest from maintainer", block)
        self.assertIn("🗄️", block)
        self.assertIn("1,200", block)
        self.assertNotIn("@maintainer", block)

    def test_old_activity_is_hidden(self):
        event = {
            "at": "2026-10-01T00:00:00Z",
            "key": "k",
            "repo": "r",
            "number": 1,
            "title": "t",
            "url": "u",
            "kind": "new",
            "emoji": "🆕",
            "detail": "Now tracked",
        }
        block = render_report(snapshot([issue()]), [event], CONFIG, NOW)
        self.assertIn("Nothing new in the last 14 days", block)

    def test_empty_snapshot(self):
        self.assertIn("No issues found", render_report(snapshot([]), [], CONFIG, NOW))

    def test_projects_sorted_by_open_issues(self):
        issues = [
            issue(key="old/busy#1", repo="old/busy", updated_at="2026-11-01T00:00:00Z"),
            issue(key="old/busy#2", repo="old/busy", updated_at="2026-11-01T00:00:00Z"),
            issue(key="new/one#1", repo="new/one", updated_at="2026-12-09T00:00:00Z"),
            issue(key="new/one#2", repo="new/one", state="closed", state_reason="completed"),
            issue(key="new/one#3", repo="new/one", state="closed", state_reason="completed"),
            issue(key="b/tie#1", repo="b/tie", updated_at="2026-12-08T00:00:00Z"),
            issue(key="a/tie#1", repo="a/tie", updated_at="2026-12-07T00:00:00Z"),
        ]
        block = render_report(snapshot(issues), [], CONFIG, NOW)
        for section in ("## 📦 By project", "## 📂 Every issue"):
            part = block.split(section, 1)[1].split("\n## ", 1)[0]
            order = sorted(("old/busy", "new/one", "b/tie", "a/tie"), key=part.index)
            self.assertEqual(order, ["old/busy", "new/one", "b/tie", "a/tie"], section)

    def test_escape_and_badge(self):
        self.assertEqual(escape("a | b <x>\n c"), "a \\| b &lt;x&gt; c")
        self.assertEqual(escape("abcdef", 4), "abc…")
        self.assertIn("Last%20change-2026--12--09", badge("Last change", "2026-12-09", "blue"))

    def test_replace_block(self):
        text = f"head\n{START}\nold\n{END}\ntail\n"
        self.assertEqual(replace_block(text, f"{START}new{END}"), f"head\n{START}new{END}\ntail\n")
        with self.assertRaises(ValueError):
            replace_block("no markers", "x")

    def test_badges_are_inline_and_outside_the_report(self):
        badges = render_badges(snapshot([issue()]), CONFIG, NOW)
        self.assertTrue(badges.startswith(BADGES_START) and badges.endswith(BADGES_END))
        self.assertNotIn("\n", badges)
        for label in ("Last%20change", "Issues%20raised-1-", "Open-1-", "Projects-1-"):
            self.assertIn(label, badges)
        self.assertNotIn("img.shields.io", render_report(snapshot([issue()]), [], CONFIG, NOW))

    def test_update_readme_fills_header_badges(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "README.md"
            path.write_text(f"![License](x) {BADGES_START}{BADGES_END}\n{START}{END}\n", encoding="utf-8")
            self.assertTrue(update_readme(path, f"{START}r{END}", f"{BADGES_START}b{BADGES_END}"))
            self.assertEqual(
                path.read_text(encoding="utf-8"),
                f"![License](x) {BADGES_START}b{BADGES_END}\n{START}r{END}\n",
            )

    def test_update_readme_reports_changes(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "README.md"
            path.write_text(f"{START}{END}\n", encoding="utf-8")
            self.assertTrue(update_readme(path, f"{START}x{END}"))
            self.assertFalse(update_readme(path, f"{START}x{END}"))


if __name__ == "__main__":
    unittest.main()
