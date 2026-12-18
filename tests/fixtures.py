"""Builders for GraphQL nodes and normalised issues used across the tests."""

from __future__ import annotations

import copy
from typing import Any

ME = "octo-me"


def node(**overrides: Any) -> dict[str, Any]:
    """A GraphQL search node for an issue on someone else's public repository."""
    base: dict[str, Any] = {
        "__typename": "Issue",
        "number": 7,
        "title": "Docs link is broken",
        "url": "https://github.com/acme/widgets/issues/7",
        "state": "OPEN",
        "stateReason": None,
        "createdAt": "2026-12-01T10:00:00Z",
        "updatedAt": "2026-12-02T10:00:00Z",
        "closedAt": None,
        "locked": False,
        "repository": {
            "nameWithOwner": "acme/widgets",
            "url": "https://github.com/acme/widgets",
            "stargazerCount": 1200,
            "isArchived": False,
            "isPrivate": False,
            "owner": {"login": "acme"},
            "primaryLanguage": {"name": "Go"},
        },
        "labels": {"nodes": [{"name": "docs"}]},
        "assignees": {"nodes": []},
        "reactions": {"totalCount": 2},
        "comments": {
            "totalCount": 2,
            "nodes": [
                {
                    "url": "https://github.com/acme/widgets/issues/7#c2",
                    "createdAt": "2026-12-02T10:00:00Z",
                    "author": {"__typename": "User", "login": "maintainer"},
                }
            ],
        },
        "earlyComments": {
            "nodes": [
                {"createdAt": "2026-12-01T11:00:00Z", "author": {"__typename": "Bot", "login": "stale"}},
                {
                    "createdAt": "2026-12-02T10:00:00Z",
                    "author": {"__typename": "User", "login": "maintainer"},
                },
            ]
        },
        "closedByPullRequestsReferences": {"nodes": []},
    }
    base.update(overrides)
    return base


def issue(**overrides: Any) -> dict[str, Any]:
    """A normalised issue record."""
    base: dict[str, Any] = {
        "key": "acme/widgets#7",
        "repo": "acme/widgets",
        "number": 7,
        "title": "Docs link is broken",
        "url": "https://github.com/acme/widgets/issues/7",
        "state": "open",
        "state_reason": None,
        "created_at": "2026-12-01T10:00:00Z",
        "updated_at": "2026-12-02T10:00:00Z",
        "closed_at": None,
        "locked": False,
        "labels": [],
        "assignees": [],
        "reactions": 0,
        "comments": 0,
        "last_comment": None,
        "first_response": None,
        "linked_prs": [],
    }
    base.update(copy.deepcopy(overrides))
    return base
