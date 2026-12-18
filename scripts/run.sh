#!/usr/bin/env bash
# Run Issue Radar locally: loads .env, falls back to the GitHub CLI's token, and passes every
# argument through to `python -m issue_radar` (try --dry-run, --offline or --help).
set -euo pipefail

REPO_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$REPO_ROOT"

if [ -f .env ]; then
  set -a
  # shellcheck source=/dev/null
  . ./.env
  set +a
fi

if [ -z "${GH_TOKEN:-}" ] && command -v gh >/dev/null 2>&1; then
  GH_TOKEN="$(gh auth token 2>/dev/null || true)"
  export GH_TOKEN
fi

PYTHON="${PYTHON:-python3}"
if ! "$PYTHON" -c 'import sys; sys.exit(sys.version_info < (3, 11))'; then
  echo "Issue Radar needs Python 3.11 or newer; set PYTHON=/path/to/python3.11" >&2
  exit 1
fi

exec "$PYTHON" -m issue_radar "$@"
