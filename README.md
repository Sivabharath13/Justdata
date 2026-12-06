# Justdata

Upload CSV or Excel files and ask questions in plain English. Justdata answers with a report that includes the method it chose, the data cleaning it did, tables, charts and a written explanation, all computed from your own data.

- **AI analyst (optional):** an LLM, through OpenRouter, Gemini or any OpenAI-compatible endpoint, plans the analysis and calls tools: data profile, method check, tested statistics, read-only SQL, sandboxed Python and charts. Code computes every number, and a grounding check removes any sentence whose numbers are not in the results.
- **Built-in rules:** without an API key, a rule-based pipeline picks and runs the method. It covers descriptive stats, group comparisons, chi-square, regression, correlation, forecasting, clustering and thematic analysis of text.
- **Report page:** the answer, key findings, headline numbers, evidence, why the method was chosen, assumption checks, limitations, data-prep steps, reproducible code, follow-up questions, and print to PDF.
- **Per-user settings:** each user picks a provider and model and adds an API key. The key is stored encrypted with AES-256-GCM.

## Stack
- **Web:** PHP 8.5 with Laravel 13, Blade, plain JS modules and Apache ECharts
- **Engine:** Python 3.11 with pandas, scipy, statsmodels and scikit-learn. A worker process picks up analysis jobs from MySQL.
- **Database:** MySQL 8 or MariaDB 10.11. Each uploaded dataset becomes a table named `ds_{id}`.

## Run locally (macOS + XAMPP)
1. Start MySQL in XAMPP (`manager-osx.app`). Then create the database `justdata` and a user for the app.
2. Set up the web app:
   ```bash
   cd web
   cp .env.example .env        # fill in DB_* and LLM_SETTINGS_KEY
   php ~/.local/bin/composer.phar install
   php artisan key:generate && php artisan migrate
   php artisan serve --port=8000
   ```
3. Set up the engine and start the worker:
   ```bash
   cd engine
   python3.11 -m venv .venv && .venv/bin/pip install -r requirements.txt
   cp .env.example .env        # same DB and LLM_SETTINGS_KEY as web/.env
   .venv/bin/python -m app.worker
   ```
4. Open http://localhost:8000, register, upload a file from `samples/`, and ask a question.

`LLM_SETTINGS_KEY` is base64 of 32 random bytes, for example from `openssl rand -base64 32`. Use the same value in both `.env` files. To turn on the AI analyst, add your provider key under **AI & settings** in the app.

## Tests
```bash
cd engine && .venv/bin/pytest -q && .venv/bin/ruff check . && .venv/bin/black --check .
cd web && php artisan test && ./vendor/bin/pint --test
```

## Docs
- [docs/code-structure.md](docs/code-structure.md): where everything lives
- [docs/schema.sql](docs/schema.sql): database schema
- [PLAN.md](PLAN.md): build plan and progress
- [DEVLOG.md](DEVLOG.md): change log
