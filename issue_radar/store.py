"""Read and write the JSON data files."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

SNAPSHOT_SCHEMA = 1


def load_json(path: Path, default: Any) -> Any:
    """Parse ``path``, or return ``default`` when it does not exist."""
    if not path.exists():
        return default
    return json.loads(path.read_text(encoding="utf-8"))


def save_json(path: Path, data: Any) -> None:
    """Write ``data`` as indented UTF-8 JSON with a trailing newline."""
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


def fingerprint(snapshot: dict[str, Any] | None) -> str:
    """What counts as a change worth committing.

    Star counts move every day on popular repositories, so only the set of repositories is
    compared, not their metadata.
    """
    if not snapshot:
        return ""
    return json.dumps(
        {"issues": snapshot["issues"], "repos": sorted(snapshot["repositories"])},
        sort_keys=True,
    )
