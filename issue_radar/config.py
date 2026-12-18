"""Load and validate the radar configuration file."""

from __future__ import annotations

import json
import re
from dataclasses import dataclass
from pathlib import Path

LOGIN_RE = re.compile(r"^[A-Za-z0-9](?:[A-Za-z0-9-]{0,38})$")


@dataclass(frozen=True)
class Config:
    """Settings for one radar run.

    Only issues on public repositories owned by someone else are tracked: the user's own
    repositories are always excluded, and so is every owner listed in ``exclude_owners``.
    """

    user: str
    exclude_owners: tuple[str, ...] = ()
    stale_days: int = 90
    recent_days: int = 14
    activity_limit: int = 1000
    snapshot_file: Path = Path("data/issues.json")
    activity_file: Path = Path("data/activity.json")
    readme_file: Path = Path("README.md")

    @property
    def excluded_owners(self) -> frozenset[str]:
        """Owners whose repositories are never tracked, lowercased."""
        return frozenset(o.lower() for o in (self.user, *self.exclude_owners))

    def search_query(self) -> str:
        """The GitHub search query that finds the tracked issues."""
        parts = [f"author:{self.user}", "is:issue", "is:public", f"-user:{self.user}"]
        parts += [f"-user:{owner}" for owner in self.exclude_owners]
        return " ".join(parts)


def _login(value: object, field: str) -> str:
    if not isinstance(value, str) or not LOGIN_RE.match(value):
        raise ValueError(f"{field} must be a GitHub login, got {value!r}")
    return value


def _positive_int(raw: dict, key: str, default: int) -> int:
    value = raw.get(key, default)
    if not isinstance(value, int) or isinstance(value, bool) or value < 1:
        raise ValueError(f"{key} must be a positive integer, got {value!r}")
    return value


def load_config(path: str | Path, *, user_override: str | None = None) -> Config:
    """Read the JSON config at ``path``; ``user_override`` replaces its ``user``."""
    raw = json.loads(Path(path).read_text(encoding="utf-8"))
    if not isinstance(raw, dict):
        raise ValueError(f"{path} must contain a JSON object")

    user = _login(user_override or raw.get("user"), "user")
    owners = raw.get("exclude_owners", [])
    if not isinstance(owners, list):
        raise ValueError("exclude_owners must be a list of GitHub logins")

    return Config(
        user=user,
        exclude_owners=tuple(_login(o, "exclude_owners[]") for o in owners),
        stale_days=_positive_int(raw, "stale_days", 90),
        recent_days=_positive_int(raw, "recent_days", 14),
        activity_limit=_positive_int(raw, "activity_limit", 1000),
    )
