# Testing rules

- Every new function or endpoint gets a test in the same change. No test = not done.
- Bug fix: write the failing test first, then fix.
- Python: pytest, tests in engine/tests/ mirroring app/. Statistical methods are tested against known answers (scipy reference values or small hand-checked fixtures in tests/fixtures/).
- PHP: PHPUnit feature tests per route: guest -> redirect/401, validation error, happy path, other user's dataset -> 403.
- JS: test pure helpers only; check pages in the browser.
- After writing code, RUN the tests: `cd engine && .venv/bin/pytest -q` and `cd web && php artisan test`. Report the summary line. Fix failures before saying done.
- Never delete, skip or weaken a failing test to make it pass. Ask me first.
- Keep fixtures tiny (under 50 rows). Include edge cases: empty file, 1 row, all nulls, mixed types, unicode headers.
