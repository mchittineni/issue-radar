# Installation

Issue Radar runs in two places: on a schedule in GitHub Actions, and on your machine when you want
to check something by hand. Both use the same command, `python -m issue_radar`.

## Requirements

- Python 3.11 or newer. There are no third-party packages to install.
- A GitHub token that can read public repositories. In Actions the built-in `GITHUB_TOKEN` is enough.

## Track your own issues

1. Fork or copy this repository.
2. Set `user` in [`config/radar.json`](config/radar.json) to your GitHub login, or set a repository
   variable named `GH_USERNAME` (**Settings → Secrets and variables → Actions → Variables**).
3. Delete `data/issues.json` and `data/activity.json` so the first run starts a fresh baseline.
4. Open the **Actions** tab, enable workflows, and run **Track Issues** once by hand.

The workflow then runs every six hours and commits only when one of your issues changed.

## Configuration

`config/radar.json`:

| Key | Default | Meaning |
|---|---|---|
| `user` | required | The GitHub login whose issues are tracked. |
| `exclude_owners` | `[]` | Extra users or organisations to leave out, for example your employer. |
| `stale_days` | `90` | An open issue with no activity for this long is marked 💤 Stale. |
| `recent_days` | `14` | How far back the Recent activity section looks. |
| `activity_limit` | `1000` | How many events `data/activity.json` keeps. |

Your own repositories are always excluded, and only public repositories are searched. The scope is
fixed: Issue Radar is for issues you raised on other people's projects.

## Tokens

| Where | Token | Notes |
|---|---|---|
| GitHub Actions | `github.token` | Used automatically. |
| GitHub Actions | `GH_TOKEN` secret | Optional. Add one only if the built-in token hits its rate limit. |
| Locally | `GH_TOKEN` or `GITHUB_TOKEN` | `scripts/run.sh` falls back to `gh auth token`. |

A fine-grained token with **no** repository access, or a classic token with **no** scopes, can read
public issues. Do not give it more.

## Running locally

```bash
cp .env.example .env               # optional: put GH_TOKEN here
./scripts/run.sh --dry-run         # fetch and print the report; writes nothing
./scripts/run.sh                   # update data/ and README.md
./scripts/run.sh --offline         # re-render README.md from data/issues.json, no API calls
./scripts/run.sh --help            # every option
```

## Troubleshooting

| Symptom | Fix |
|---|---|
| `A GitHub token is required` | Export `GH_TOKEN`, or log in with `gh auth login`. |
| `README must contain <!-- START_ISSUE_RADAR -->` | Restore the two marker comments in `README.md`. |
| An issue shows 👻 *No longer found* | It was deleted or transferred, or its repository is no longer public. |
| The workflow never commits | Nothing changed. Check the run summary: it lists the changes it found. |
