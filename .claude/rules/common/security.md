# Security rules (always apply)

- Never hardcode secrets. PHP reads them via config()/env(); Python via pydantic-settings from .env.
- .env is in .gitignore. Keep .env.example updated with empty values only.
- Never print, log or commit API keys, passwords, tokens or DB credentials. If you see one in code, stop and tell me.
- All SQL uses Eloquent, the query builder or SQLAlchemy bound params. Never concatenate user input into SQL.
- Dataset table names (ds_{id}) are built from integer IDs only, never from user text.
- Validate every input: Laravel FormRequest in PHP, Pydantic models in Python.
- Uploads: only .csv .xlsx .xls; size limit from config; stored outside the public web root; random file names; check MIME type, not just the extension.
- Blade: always {{ }}. Never {!! !!} with user or dataset values. In JS use textContent, never innerHTML, for data.
- User-connected MySQL uses a read-only account. Reject any query that is not a single SELECT.
- LLM-generated code runs only in the sandbox (no network, CPU/RAM/time limits). Never exec() it in the API or worker process.
- Send the LLM only profiles, summaries and small masked samples. Never full datasets or PII columns.
- Every route except login/register requires auth. Every dataset/job request checks ownership (Policy).
- CSRF on all forms. Rate-limit login and analysis endpoints.
