import unittest

from issue_radar.changes import diff
from tests.fixtures import ME, issue

AT = "2026-12-10T00:00:00Z"


def kinds(old, new):
    return [e["kind"] for e in diff(old, new, ME, AT)]


class DiffTest(unittest.TestCase):
    def test_first_run_is_a_baseline(self):
        self.assertEqual(diff(None, [issue()], ME, AT), [])

    def test_no_change(self):
        self.assertEqual(kinds([issue()], [issue()]), [])

    def test_new_and_gone(self):
        self.assertEqual(kinds([], [issue()]), ["new"])
        self.assertEqual(kinds([issue()], []), ["gone"])

    def test_close_and_reopen(self):
        closed = issue(state="closed", state_reason="not_planned")
        [event] = diff([issue()], [closed], ME, AT)
        self.assertEqual((event["kind"], event["emoji"]), ("closed", "🚫"))
        self.assertEqual(kinds([closed], [issue()]), ["reopened"])

    def test_comments_are_attributed(self):
        reply = issue(comments=2, last_comment={"author": "maintainer", "bot": False, "at": AT, "url": "u"})
        mine = issue(comments=1, last_comment={"author": ME, "bot": False, "at": AT, "url": "u"})
        bot = issue(comments=1, last_comment={"author": "stale[bot]", "bot": True, "at": AT, "url": "u"})
        [event] = diff([issue()], [reply], ME, AT)
        self.assertEqual(event["kind"], "reply")
        self.assertEqual(event["detail"], "2 new comments, latest from maintainer")
        self.assertEqual(kinds([issue()], [mine]), ["comment"])
        self.assertEqual(diff([issue()], [bot], ME, AT)[0]["emoji"], "🤖")

    def test_deleted_comments_are_not_news(self):
        self.assertEqual(kinds([issue(comments=3)], [issue(comments=2)]), [])

    def test_labels_assignees_title_and_lock(self):
        new = issue(labels=["bug"], assignees=["maintainer"], title="Renamed", locked=True)
        self.assertEqual(kinds([issue()], [new]), ["labeled", "assigned", "renamed", "locked"])
        self.assertEqual(kinds([issue(labels=["bug"])], [issue()]), ["unlabeled"])

    def test_pull_request_lifecycle(self):
        pr = {"repo": "acme/widgets", "number": 9, "url": "u", "title": "t", "state": "OPEN"}
        opened = issue(linked_prs=[pr])
        self.assertEqual(kinds([issue()], [opened]), ["pr_linked"])
        self.assertEqual(kinds([opened], [issue(linked_prs=[{**pr, "state": "MERGED"}])]), ["pr_merged"])
        self.assertEqual(kinds([opened], [issue(linked_prs=[{**pr, "state": "CLOSED"}])]), ["pr_closed"])


if __name__ == "__main__":
    unittest.main()
