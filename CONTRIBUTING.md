# Contributing

Thanks for helping. Issue Radar is small on purpose: standard-library Python, one search, and a
report rendered into `README.md`.

## Layout

| Path | What lives there |
|---|---|
| `issue_radar/collect.py` | The GraphQL search and the normalised issue records. |
| `issue_radar/changes.py` | Comparing two snapshots and describing what changed. |
| `issue_radar/status.py` | Each issue's status and the headline numbers. |
| `issue_radar/render.py` | The Markdown report between the README markers. |
| `issue_radar/cli.py` | The command line that ties the steps together. |
| `config/radar.json` | Who is tracked, and the thresholds. |
| `data/` | The generated snapshot and activity log. Never edit by hand. |
| `tests/` | `unittest` suites; no network access. |

## Development

```bash
python3 -m unittest discover -s tests -t .     # tests
ruff check .                                   # lint
python3 -m issue_radar --dry-run               # see the report without writing anything
pip install pre-commit && pre-commit install   # optional: run the checks on every commit
```

## Guidelines

- Keep the runtime dependency-free.
- Add or update a test for every behaviour change.
- Never @-mention people or link upstream issues from comments, issues or pull requests in this
  repository: GitHub would add a backlink to every upstream issue. The README is safe because GitHub
  does not add backlinks from file content.
- Use [Conventional Commits](https://www.conventionalcommits.org/): `feat(render): add a labels column`.
- Regenerate `README.md` and `data/` with the tool rather than editing them.
