"""A small GitHub GraphQL client built on the standard library."""

from __future__ import annotations

import json
import logging
import os
import time
import urllib.error
import urllib.request
from typing import Any

API_URL = "https://api.github.com/graphql"
USER_AGENT = "issue-radar"
RETRY_STATUS = frozenset({500, 502, 503, 504})

log = logging.getLogger(__name__)


class GitHubError(RuntimeError):
    """GitHub returned an error the client could not retry past."""


def token_from_env() -> str | None:
    """The token to authenticate with: ``GH_TOKEN`` first, then ``GITHUB_TOKEN``."""
    return os.environ.get("GH_TOKEN") or os.environ.get("GITHUB_TOKEN") or None


def _rate_limited(exc: urllib.error.HTTPError) -> bool:
    if exc.code not in (403, 429):
        return False
    return bool(exc.headers.get("Retry-After")) or exc.headers.get("X-RateLimit-Remaining") == "0"


class GraphQLClient:
    """Send GraphQL queries, retrying server errors and rate limits with backoff."""

    def __init__(
        self,
        token: str | None,
        *,
        api_url: str = API_URL,
        retries: int = 4,
        timeout: float = 30.0,
    ) -> None:
        if not token:
            raise GitHubError("A GitHub token is required: set GH_TOKEN or GITHUB_TOKEN.")
        self._token = token
        self.api_url = api_url
        self.retries = retries
        self.timeout = timeout

    def query(self, query: str, variables: dict[str, Any] | None = None) -> dict[str, Any]:
        """Run ``query`` and return its ``data`` object."""
        payload = json.dumps({"query": query, "variables": variables or {}}).encode("utf-8")
        for attempt in range(1, self.retries + 1):
            request = urllib.request.Request(
                self.api_url,
                data=payload,
                method="POST",
                headers={
                    "Authorization": f"bearer {self._token}",
                    "Content-Type": "application/json",
                    "User-Agent": USER_AGENT,
                },
            )
            try:
                with urllib.request.urlopen(request, timeout=self.timeout) as response:
                    body = json.load(response)
            except urllib.error.HTTPError as exc:
                detail = exc.read().decode("utf-8", "replace")[:300]
                retryable = exc.code in RETRY_STATUS or _rate_limited(exc)
                if retryable and attempt < self.retries:
                    self._wait(attempt, exc.headers.get("Retry-After"), f"HTTP {exc.code}")
                    continue
                raise GitHubError(f"GitHub returned HTTP {exc.code}: {detail}") from exc
            except (urllib.error.URLError, TimeoutError) as exc:
                if attempt < self.retries:
                    self._wait(attempt, None, str(exc))
                    continue
                raise GitHubError(f"Could not reach GitHub: {exc}") from exc

            errors = body.get("errors")
            if errors:
                limited = any(e.get("type") == "RATE_LIMITED" for e in errors)
                if limited and attempt < self.retries:
                    self._wait(attempt, None, "GraphQL rate limit")
                    continue
                raise GitHubError("; ".join(e.get("message", "unknown error") for e in errors))
            return body["data"]
        raise GitHubError("GitHub request failed after retries")  # pragma: no cover

    @staticmethod
    def _wait(attempt: int, retry_after: str | None, reason: str) -> None:
        delay = float(retry_after) if retry_after and retry_after.isdigit() else min(60, 2**attempt)
        log.warning("%s, retrying in %.0f s (attempt %d)", reason, delay, attempt)
        time.sleep(delay)
