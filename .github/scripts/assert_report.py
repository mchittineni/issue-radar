#!/usr/bin/env python3
"""Fail if a rendered report is missing its markers, a section, or has a broken table row."""

from __future__ import annotations

import re
import sys
from pathlib import Path

START, END = "<!-- START_ISSUE_RADAR -->", "<!-- END_ISSUE_RADAR -->"
BADGES_START, BADGES_END = "<!-- START_ISSUE_RADAR_BADGES -->", "<!-- END_ISSUE_RADAR_BADGES -->"
BADGES = ("Last change", "Issues raised", "Open", "Projects")
SECTIONS = (
    "At a glance",
    "Needs your reply",
    "By project",
    "Every issue",
    "Status legend",
)


def check(text: str) -> list[str]:
    problems = []
    if text.count(START) != 1 or text.count(END) != 1:
        return [f"expected exactly one {START} and one {END}"]
    block = text.split(START, 1)[1].split(END, 1)[0]
    if text.count(BADGES_START) != 1 or text.count(BADGES_END) != 1:
        problems.append(f"expected exactly one {BADGES_START} and one {BADGES_END}")
    else:
        header = text.split(BADGES_START, 1)[1].split(BADGES_END, 1)[0]
        problems += [f"missing badge: {b}" for b in BADGES if f"![{b}]" not in header]
    if "No issues found" in block:
        return problems
    problems += [
        f"missing section: {s}"
        for s in SECTIONS
        if f" {s}\n" not in block and f"<strong>{s}</strong>" not in block
    ]
    if block.count("<details>") != block.count("</details>"):
        problems.append("unbalanced <details> tags")

    width = None
    for number, line in enumerate(block.splitlines(), 1):
        if not line.startswith("|"):
            width = None
            continue
        cells = len(re.split(r"(?<!\\)\|", line)) - 2
        if width is None:
            width = cells
        elif cells != width:
            problems.append(f"line {number}: {cells} cells, the table header has {width}")
    return problems


def main() -> int:
    if len(sys.argv) != 2:
        print("usage: assert_report.py REPORT.md", file=sys.stderr)
        return 2
    problems = check(Path(sys.argv[1]).read_text(encoding="utf-8"))
    for problem in problems:
        print(f"::error::{problem}")
    if not problems:
        print("report is well formed")
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())
