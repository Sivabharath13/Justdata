# AI Data Analysis Platform

Users upload CSV/Excel or connect MySQL, ask a question in plain words, and get a validated analysis method, cleaned data, and results as tables, charts and an explained report - using only their data.

## Stack
- Web: PHP 8.5 (XAMPP) + Laravel 13, Blade, HTML/CSS/JS (ES modules), Apache ECharts, Tabulator
- DB: XAMPP MariaDB 10.11 locally (MySQL 8 in prod), database `justdata` - app tables + each uploaded dataset as table ds_{id}
- Engine: Python 3.11 (engine/.venv), FastAPI + worker, pandas, numpy, scipy, statsmodels, scikit-learn
- Queue: Laravel writes analysis_jobs; Python worker claims and runs them
- LLM: called only from engine/app/llm/ (key in engine/.env)

## Read first
- docs/code-structure.md - where everything lives. Read before opening code.
- PLAN.md - current phase and active slice. Work only on the active slice.
- DEVLOG.md - add an entry after every change.

## Environment (macOS + XAMPP)
- PHP is not on PATH: run `export PATH=/Applications/XAMPP/xamppfiles/bin:$PATH` first. That dir also has a Perl `head` that shadows /usr/bin/head - in scripts use /usr/bin/head or call php by full path.
- Composer: `php ~/.local/bin/composer.phar ...`
- MySQL: start it in XAMPP manager (manager-osx.app). Port 3306, app user `justdata_app`.

## Commands
- Web: `cd web && php artisan serve` | tests `php artisan test` | migrate `php artisan migrate` | format `./vendor/bin/pint`
- Engine: `cd engine && .venv/bin/uvicorn app.main:app --reload --port 8001` | worker `.venv/bin/python -m app.worker` | tests `.venv/bin/pytest -q` | lint `.venv/bin/ruff check . && .venv/bin/black --check .`

## Golden rules
1. Code computes every number. The LLM plans and explains only.
2. Loop: planner -> search-first -> build -> test -> code-reviewer -> commit -> DEVLOG + PLAN.
3. One slice at a time, small commits.
4. Login, uploads, user DBs, sandbox, LLM prompts, exports -> also run security-reviewer.
