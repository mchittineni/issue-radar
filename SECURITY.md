# Security Policy

## Reporting a vulnerability

Please report security issues privately through
[GitHub's advisory form](https://github.com/mchittineni/issue-radar/security/advisories/new).
Do not open a public issue. You can expect a reply within a week.

## What matters here

- **Tokens.** The tracker only reads public data. Use the built-in `GITHUB_TOKEN` or a token with no
  scopes. Never commit `.env`; it is git-ignored.
- **Workflow permissions.** The scheduled workflow has `contents: write` only to commit the report.
  The pull-request workflow is read-only.
- **Pinned Actions.** Every Action is pinned to a commit SHA and kept current by Dependabot.
- **Generated content.** Issue titles come from other people. The renderer escapes them so they
  cannot break the Markdown tables or inject HTML.
