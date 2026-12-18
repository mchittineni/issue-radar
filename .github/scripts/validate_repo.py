#!/usr/bin/env python3
"""Check that every config file parses and the tracked data is internally consistent."""

from __future__ import annotations

import json
import sys
import tomllib
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from issue_radar.config import load_config  # noqa: E402

ISSUE_FIELDS = {"key", "repo", "number", "title", "url", "state", "updated_at", "comments", "labels"}


def main() -> int:
    errors: list[str] = []
    try:
        import yaml
    except ImportError:
        yaml = None
        print("pyyaml not installed; skipping YAML parsing")

    if yaml:
        for path in sorted((ROOT / ".github").rglob("*.yml")):
            try:
                yaml.safe_load(path.read_text(encoding="utf-8"))
            except yaml.YAMLError as exc:
                errors.append(f"{path.relative_to(ROOT)}: {exc}")
    try:
        tomllib.loads((ROOT / "pyproject.toml").read_text(encoding="utf-8"))
    except tomllib.TOMLDecodeError as exc:
        errors.append(f"pyproject.toml: {exc}")

    try:
        config = load_config(ROOT / "config/radar.json")
    except (ValueError, json.JSONDecodeError) as exc:
        errors.append(f"config/radar.json: {exc}")
        config = None

    snapshot_path = ROOT / "data/issues.json"
    if snapshot_path.exists():
        snapshot = json.loads(snapshot_path.read_text(encoding="utf-8"))
        issues = snapshot.get("issues", [])
        repos = snapshot.get("repositories", {})
        excluded = config.excluded_owners if config else frozenset()
        keys = [i.get("key") for i in issues]
        if len(keys) != len(set(keys)):
            errors.append("data/issues.json: duplicate issue keys")
        for issue in issues:
            missing = ISSUE_FIELDS - issue.keys()
            if missing:
                errors.append(f"{issue.get('key')}: missing {sorted(missing)}")
                continue
            if issue["repo"] not in repos:
                errors.append(f"{issue['key']}: repository has no metadata")
            if issue["repo"].split("/")[0].lower() in excluded:
                errors.append(f"{issue['key']}: repository owner is excluded and must not be tracked")
    activity_path = ROOT / "data/activity.json"
    if activity_path.exists() and not isinstance(json.loads(activity_path.read_text("utf-8")), list):
        errors.append("data/activity.json must be a list")

    readme = (ROOT / "README.md").read_text(encoding="utf-8")
    for marker in (
        "<!-- START_ISSUE_RADAR -->",
        "<!-- END_ISSUE_RADAR -->",
        "<!-- START_ISSUE_RADAR_BADGES -->",
        "<!-- END_ISSUE_RADAR_BADGES -->",
    ):
        if readme.count(marker) != 1:
            errors.append(f"README.md must contain {marker} exactly once")

    for error in errors:
        print(f"::error::{error}")
    print("all checks passed" if not errors else f"{len(errors)} problem(s)")
    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main())
