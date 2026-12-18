## What changed

<!-- One or two sentences: what does this pull request do, and why? -->

## Type of change

- [ ] 🐛 Bug fix
- [ ] ✨ Feature: new data, a new report section, or a new option
- [ ] 🎨 Report layout: changes how the generated README looks
- [ ] 📝 Docs only
- [ ] 🔧 Tooling: workflows, pre-commit, dependencies

## Related issues

<!-- e.g. Closes #12 -->

## How it was verified

```bash
# python -m unittest discover -s tests -t .
# python -m issue_radar --dry-run
```

## Checklist

- [ ] Tests pass and cover the change
- [ ] No secrets, tokens, or private data in the diff
- [ ] Commit messages follow Conventional Commits
- [ ] `README.md` and `data/*.json` were regenerated, not edited by hand
