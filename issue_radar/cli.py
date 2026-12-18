"""Command-line entry point: fetch, compare, record, and render."""

from __future__ import annotations

import argparse
import logging
import os
import sys
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from issue_radar.changes import diff
from issue_radar.collect import fetch_issues
from issue_radar.config import load_config
from issue_radar.github import GitHubError, GraphQLClient, token_from_env
from issue_radar.render import render_badges, render_report, update_readme
from issue_radar.store import SNAPSHOT_SCHEMA, fingerprint, load_json, save_json

log = logging.getLogger("issue_radar")


def parse_args(argv: list[str] | None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        prog="issue_radar",
        description="Track the issues you raised on public open-source repositories.",
    )
    parser.add_argument("-c", "--config", default="config/radar.json", help="config file")
    parser.add_argument("-r", "--readme", help="README to write the report into")
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument(
        "--offline", action="store_true", help="re-render from the saved snapshot, no API calls"
    )
    mode.add_argument("--dry-run", action="store_true", help="fetch and render, but write no data files")
    parser.add_argument("-v", "--verbose", action="store_true", help="debug logging")
    return parser.parse_args(argv)


def write_step_summary(events: list[dict[str, Any]], snapshot: dict[str, Any]) -> None:
    """Append a run summary to the GitHub Actions job page when running in Actions."""
    target = os.environ.get("GITHUB_STEP_SUMMARY")
    if not target:
        return
    open_count = sum(i["state"] == "open" for i in snapshot["issues"])
    lines = [
        "### 🛰️ Issue Radar",
        "",
        f"- Tracked issues: **{len(snapshot['issues'])}** ({open_count} open)",
        f"- Changes this run: **{len(events)}**",
        "",
    ]
    lines += [f"- {e['emoji']} [{e['key']}]({e['url']}): {e['detail']}" for e in events[:100]]
    with open(target, "a", encoding="utf-8") as handle:
        handle.write("\n".join(lines) + "\n")


def run(args: argparse.Namespace) -> int:
    config = load_config(args.config, user_override=os.environ.get("GH_USERNAME"))
    now = datetime.now(UTC).replace(microsecond=0)
    stamp = now.isoformat().replace("+00:00", "Z")

    previous = load_json(config.snapshot_file, None)
    activity: list[dict[str, Any]] = load_json(config.activity_file, [])
    same_user = bool(previous) and previous.get("user", "").lower() == config.user.lower()
    events: list[dict[str, Any]] = []

    if args.offline:
        if not previous:
            log.error("no snapshot at %s; run once without --offline", config.snapshot_file)
            return 1
        snapshot = previous
    else:
        client = GraphQLClient(token_from_env())
        query = config.search_query()
        log.info("searching: %s", query)
        issues, repositories = fetch_issues(client, query, config.user, config.excluded_owners)
        events = diff(previous["issues"] if same_user else None, issues, config.user, stamp)
        snapshot = {
            "schema": SNAPSHOT_SCHEMA,
            "user": config.user,
            "query": query,
            "tracking_since": previous.get("tracking_since", stamp) if same_user else stamp,
            "changed_at": stamp,
            "repositories": repositories,
            "issues": issues,
        }
        changed = not same_user or fingerprint(previous) != fingerprint(snapshot)
        if not changed:
            snapshot["changed_at"] = previous["changed_at"]
        activity = (events + activity)[: config.activity_limit]
        log.info("%d issues, %d change(s) since the last run", len(issues), len(events))
        if not args.dry_run:
            if changed:
                save_json(config.snapshot_file, snapshot)
            if events or not config.activity_file.exists():
                save_json(config.activity_file, activity)

    block = render_report(snapshot, activity, config, now)
    badges = render_badges(snapshot, config, now)
    readme = Path(args.readme) if args.readme else config.readme_file
    if args.dry_run and not args.readme:
        print(f"{badges}\n\n{block}")
    elif not readme.exists():
        readme.write_text(f"# Issue Radar\n\n{badges}\n\n{block}\n", encoding="utf-8")
        log.info("created %s", readme)
    else:
        changed = update_readme(readme, block, badges)
        log.info("%s %s", readme, "updated" if changed else "unchanged")

    write_step_summary(events, snapshot)
    return 0


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)
    logging.basicConfig(
        level=logging.DEBUG if args.verbose else logging.INFO,
        format="%(asctime)s %(levelname)s %(message)s",
    )
    try:
        return run(args)
    except (GitHubError, ValueError, OSError) as exc:
        log.error("%s", exc)
        return 1


if __name__ == "__main__":  # pragma: no cover
    sys.exit(main())
