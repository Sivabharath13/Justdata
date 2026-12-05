# Git workflow

- One branch per slice: feat/M04-upload, fix/M11-ttest-nan.
- Small commits: one logical change, tests passing.
- Conventional commits with slice ID: "feat(M04): parse multi-sheet Excel files".
- Never commit .env, storage/, uploads/, vendor/, node_modules/, .venv/, data files.
- Before each commit: tests + linters pass, DEVLOG.md entry added, PLAN.md checkbox updated.
- Merge to main only when the slice's Definition of Done is met.
- Never force-push main or rewrite pushed history.
- Ask before any destructive command: reset --hard, clean -fd, branch -D, dropping tables.
