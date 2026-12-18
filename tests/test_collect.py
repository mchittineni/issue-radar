import unittest
from datetime import date

from issue_radar.collect import fetch_issues, is_tracked, normalize_issue, plan_queries
from tests.fixtures import ME, node


class NormalizeTest(unittest.TestCase):
    def test_first_response_skips_bots_and_me(self):
        issue, repo = normalize_issue(node(), ME)
        self.assertEqual(issue["key"], "acme/widgets#7")
        self.assertEqual(issue["first_response"], {"author": "maintainer", "at": "2026-12-02T10:00:00Z"})
        self.assertEqual(issue["last_comment"]["author"], "maintainer")
        self.assertFalse(issue["last_comment"]["bot"])
        self.assertEqual(issue["labels"], ["docs"])
        self.assertEqual(repo["stars"], 1200)

    def test_closed_state_reason_is_lowercased(self):
        issue, _ = normalize_issue(node(state="CLOSED", stateReason="NOT_PLANNED"), ME)
        self.assertEqual((issue["state"], issue["state_reason"]), ("closed", "not_planned"))

    def test_deleted_author_becomes_ghost(self):
        comments = {
            "totalCount": 1,
            "nodes": [{"url": "u", "createdAt": "2026-12-02T10:00:00Z", "author": None}],
        }
        issue, _ = normalize_issue(node(comments=comments), ME)
        self.assertEqual(issue["last_comment"]["author"], "ghost")


class TrackedTest(unittest.TestCase):
    def test_own_and_private_repositories_are_never_tracked(self):
        excluded = frozenset({ME})
        self.assertTrue(is_tracked(node(), excluded))
        own = node()
        own["repository"] = {**own["repository"], "owner": {"login": "Octo-Me"}}
        self.assertFalse(is_tracked(own, excluded))
        private = node()
        private["repository"] = {**private["repository"], "isPrivate": True}
        self.assertFalse(is_tracked(private, excluded))


class FakeClient:
    """Answers search queries from a fixed list of nodes, honouring date windows."""

    def __init__(self, nodes, counts=None):
        self.nodes = nodes
        self.counts = counts or {}
        self.queries = []

    def query(self, _query, variables):
        q = variables["q"]
        self.queries.append(q)
        count = next((v for k, v in self.counts.items() if k in q), len(self.nodes))
        start = int(variables["after"] or 0)
        page = self.nodes[start : start + variables["first"]]
        end = start + len(page)
        return {
            "search": {
                "issueCount": count,
                "pageInfo": {"hasNextPage": end < len(self.nodes), "endCursor": str(end)},
                "nodes": page,
            }
        }


class FetchTest(unittest.TestCase):
    def test_pages_through_results_and_filters_own_repositories(self):
        own = node(number=1)
        own["repository"] = {**own["repository"], "nameWithOwner": f"{ME}/x", "owner": {"login": ME}}
        nodes = [node(number=n) for n in (3, 2)] + [own, {"__typename": "PullRequest"}]
        client = FakeClient(nodes)
        issues, repos = fetch_issues(client, "q", ME, frozenset({ME}), page_size=2)
        self.assertEqual([i["number"] for i in issues], [2, 3])
        self.assertEqual(list(repos), ["acme/widgets"])

    def test_splits_queries_above_search_cap(self):
        client = FakeClient(
            [],
            counts={
                "created:2026-01-01..2026-01-02": 1500,
                "2026-01-01..2026-01-01": 600,
                "2026-01-02..2026-01-02": 0,
            },
        )
        windows = plan_queries(client, "q", date(2026, 1, 1), date(2026, 1, 2))
        self.assertEqual(windows, ["q created:2026-01-01..2026-01-01"])


if __name__ == "__main__":
    unittest.main()
