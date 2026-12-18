import unittest
from datetime import UTC, datetime, timedelta

from issue_radar.status import classify, format_duration, summarize
from tests.fixtures import ME, issue

NOW = datetime(2026, 12, 10, tzinfo=UTC)


def status_of(**overrides):
    return classify(issue(**overrides), ME, NOW, stale_days=90).key


class ClassifyTest(unittest.TestCase):
    def test_closed_reasons(self):
        self.assertEqual(status_of(state="closed", state_reason="completed"), "resolved")
        self.assertEqual(status_of(state="closed", state_reason="not_planned"), "not_planned")
        self.assertEqual(status_of(state="closed", state_reason="duplicate"), "duplicate")
        self.assertEqual(status_of(state="closed"), "closed")

    def test_reply_from_someone_else_needs_you(self):
        last = {"author": "maintainer", "bot": False, "at": "2026-12-02T10:00:00Z", "url": "u"}
        self.assertEqual(status_of(last_comment=last), "awaiting_you")

    def test_bot_or_own_comment_does_not_need_you(self):
        bot = {"author": "stale[bot]", "bot": True, "at": "2026-12-02T10:00:00Z", "url": "u"}
        mine = {"author": ME.upper(), "bot": False, "at": "2026-12-02T10:00:00Z", "url": "u"}
        self.assertEqual(status_of(last_comment=bot), "no_response")
        reply = {"author": "maintainer", "at": "2026-12-01T12:00:00Z"}
        self.assertEqual(status_of(last_comment=mine, first_response=reply), "in_discussion")

    def test_linked_pull_requests(self):
        pr = {"repo": "acme/widgets", "number": 9, "url": "u", "title": "t"}
        self.assertEqual(status_of(linked_prs=[{**pr, "state": "OPEN"}]), "fix_in_progress")
        self.assertEqual(status_of(linked_prs=[{**pr, "state": "MERGED"}]), "fix_merged")

    def test_stale_triaged_and_silent(self):
        self.assertEqual(status_of(updated_at="2026-01-01T00:00:00Z"), "stale")
        self.assertEqual(status_of(labels=["bug"]), "triaged")
        self.assertEqual(status_of(), "no_response")


class SummaryTest(unittest.TestCase):
    def test_numbers(self):
        issues = [
            issue(key="a#1", first_response={"author": "m", "at": "2026-12-01T14:00:00Z"}),
            issue(key="a#2", state="closed", state_reason="completed", closed_at="2026-12-04T10:00:00Z"),
            issue(key="b#3", repo="b"),
        ]
        stats = summarize(issues, ME, NOW, 90)
        self.assertEqual((stats["total"], stats["open"], stats["projects"]), (3, 2, 2))
        self.assertEqual(stats["response_rate"], 67)
        self.assertEqual(stats["median_first_reply"], timedelta(hours=4))
        self.assertEqual(stats["counts"]["resolved"], 1)

    def test_format_duration(self):
        self.assertEqual(format_duration(None), "—")
        self.assertEqual(format_duration(timedelta(minutes=5)), "< 1 h")
        self.assertEqual(format_duration(timedelta(hours=5)), "5 h")
        self.assertEqual(format_duration(timedelta(days=3)), "3 d")
        self.assertEqual(format_duration(timedelta(days=21)), "3 wk")


if __name__ == "__main__":
    unittest.main()
