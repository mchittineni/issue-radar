"""Find the user's issues on GitHub and normalise them into plain records."""

from __future__ import annotations

import logging
from datetime import date, timedelta
from typing import Any, Protocol

log = logging.getLogger(__name__)

# GitHub search never returns more than this many results for one query.
SEARCH_CAP = 1000
EARLIEST = date(2008, 1, 1)

SEARCH_QUERY = """
query($q: String!, $first: Int!, $after: String) {
  rateLimit { cost remaining resetAt }
  search(query: $q, type: ISSUE, first: $first, after: $after) {
    issueCount
    pageInfo { hasNextPage endCursor }
    nodes {
      __typename
      ... on Issue {
        number title url state stateReason createdAt updatedAt closedAt locked
        repository {
          nameWithOwner url stargazerCount isArchived isPrivate
          owner { login }
          primaryLanguage { name }
        }
        labels(first: 20) { nodes { name } }
        assignees(first: 10) { nodes { login } }
        reactions { totalCount }
        comments(last: 1) {
          totalCount
          nodes { url createdAt author { __typename login } }
        }
        earlyComments: comments(first: 20) {
          nodes { createdAt author { __typename login } }
        }
        closedByPullRequestsReferences(first: 5, includeClosedPrs: true) {
          nodes { number url state title repository { nameWithOwner } }
        }
      }
    }
  }
}
"""


class Client(Protocol):
    def query(self, query: str, variables: dict[str, Any] | None = None) -> dict[str, Any]: ...


def _actor(node: dict[str, Any]) -> tuple[str, bool]:
    """The login of a comment's author, and whether it is a bot."""
    actor = node.get("author") or {}
    login = actor.get("login") or "ghost"
    return login, actor.get("__typename") == "Bot" or login.endswith("[bot]")


def _names(connection: dict[str, Any] | None, field: str) -> list[str]:
    nodes = (connection or {}).get("nodes") or []
    return sorted((n[field] for n in nodes if n), key=str.lower)


def normalize_issue(node: dict[str, Any], me: str) -> tuple[dict[str, Any], dict[str, Any]]:
    """Turn one GraphQL search node into an issue record and its repository record."""
    repo = node["repository"]
    me_lower = me.lower()

    comments = node.get("comments") or {}
    last_comment = None
    last_nodes = comments.get("nodes") or []
    if last_nodes:
        login, bot = _actor(last_nodes[-1])
        last_comment = {
            "author": login,
            "bot": bot,
            "at": last_nodes[-1]["createdAt"],
            "url": last_nodes[-1]["url"],
        }

    first_response = None
    for comment in (node.get("earlyComments") or {}).get("nodes") or []:
        login, bot = _actor(comment)
        if not bot and login.lower() != me_lower:
            first_response = {"author": login, "at": comment["createdAt"]}
            break

    linked_prs = [
        {
            "repo": pr["repository"]["nameWithOwner"],
            "number": pr["number"],
            "url": pr["url"],
            "state": pr["state"],
            "title": pr["title"],
        }
        for pr in (node.get("closedByPullRequestsReferences") or {}).get("nodes") or []
        if pr
    ]

    reason = node.get("stateReason")
    issue = {
        "key": f"{repo['nameWithOwner']}#{node['number']}",
        "repo": repo["nameWithOwner"],
        "number": node["number"],
        "title": node["title"],
        "url": node["url"],
        "state": node["state"].lower(),
        "state_reason": reason.lower() if reason else None,
        "created_at": node["createdAt"],
        "updated_at": node["updatedAt"],
        "closed_at": node.get("closedAt"),
        "locked": bool(node.get("locked")),
        "labels": _names(node.get("labels"), "name"),
        "assignees": _names(node.get("assignees"), "login"),
        "reactions": (node.get("reactions") or {}).get("totalCount", 0),
        "comments": comments.get("totalCount", 0),
        "last_comment": last_comment,
        "first_response": first_response,
        "linked_prs": linked_prs,
    }
    repository = {
        "url": repo["url"],
        "stars": repo.get("stargazerCount", 0),
        "archived": bool(repo.get("isArchived")),
        "language": (repo.get("primaryLanguage") or {}).get("name"),
    }
    return issue, repository


def is_tracked(node: dict[str, Any], excluded_owners: frozenset[str]) -> bool:
    """Only public repositories owned by someone else are tracked."""
    repo = node.get("repository") or {}
    owner = ((repo.get("owner") or {}).get("login") or "").lower()
    return not repo.get("isPrivate") and owner not in excluded_owners


def _search(client: Client, q: str, first: int, after: str | None) -> dict[str, Any]:
    data = client.query(SEARCH_QUERY, {"q": q, "first": first, "after": after})
    limit = data.get("rateLimit") or {}
    log.debug("search cost %s, %s points left", limit.get("cost"), limit.get("remaining"))
    return data["search"]


def plan_queries(client: Client, base: str, start: date, end: date, depth: int = 0) -> list[str]:
    """Split ``base`` into creation-date windows that each fit under the search cap."""
    q = f"{base} created:{start.isoformat()}..{end.isoformat()}"
    count = _search(client, q, 1, None)["issueCount"]
    if count <= SEARCH_CAP or start >= end or depth >= 24:
        if count > SEARCH_CAP:
            log.warning("%d issues created on %s; only %d are visible", count, start, SEARCH_CAP)
        return [q] if count else []
    middle = start + (end - start) // 2
    return plan_queries(client, base, start, middle, depth + 1) + plan_queries(
        client, base, middle + timedelta(days=1), end, depth + 1
    )


def fetch_issues(
    client: Client,
    query: str,
    me: str,
    excluded_owners: frozenset[str],
    *,
    page_size: int = 50,
    today: date | None = None,
) -> tuple[list[dict[str, Any]], dict[str, dict[str, Any]]]:
    """Every issue matching ``query``, plus the repositories they belong to."""
    total = _search(client, query, 1, None)["issueCount"]
    if total > SEARCH_CAP:
        queries = plan_queries(client, query, EARLIEST, today or date.today())
    else:
        queries = [query] if total else []
    log.info("search matched %d issues in %d query window(s)", total, len(queries))

    issues: dict[str, dict[str, Any]] = {}
    repositories: dict[str, dict[str, Any]] = {}
    skipped = 0
    for q in queries:
        after = None
        while True:
            page = _search(client, q, page_size, after)
            for node in page["nodes"]:
                if not node or node.get("__typename") != "Issue":
                    continue
                if not is_tracked(node, excluded_owners):
                    skipped += 1
                    continue
                issue, repository = normalize_issue(node, me)
                issues[issue["key"]] = issue
                repositories[issue["repo"]] = repository
            if not page["pageInfo"]["hasNextPage"]:
                break
            after = page["pageInfo"]["endCursor"]

    if skipped:
        log.info("skipped %d issues on private or excluded repositories", skipped)
    ordered = sorted(issues.values(), key=lambda i: (i["repo"].lower(), i["number"]))
    return ordered, dict(sorted(repositories.items(), key=lambda kv: kv[0].lower()))
