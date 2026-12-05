# PLAN

Current phase: 1 | Active slice: M02
Legend: [ ] todo  [~] in progress  [x] done
Each slice is a vertical cut: migration + PHP + Python + UI + tests.

## Phase 0 - Setup
### M01 Project skeleton and tooling [x]
search-first: laravel/laravel, FastAPI TestClient, pydantic-settings - no custom tooling
- [x] Tooling: XAMPP PHP 8.5 + MariaDB 10.11, Composer 2 (~/.local/bin/composer.phar), Python 3.11 via uv
- [x] Kit files: .claude/rules, agents, skills; CLAUDE.md, PLAN.md, DEVLOG.md, docs/
- [x] web/: Laravel 13 project, .env -> XAMPP MySQL, GET /health + feature test
- [x] engine/: venv, requirements.txt, pyproject (ruff/black/pytest), config.py, db.py, /health + test
- [x] .gitignore, engine/.env.example, .githooks/pre-commit
- [x] Create MySQL database `justdata` + user `justdata_app`; php artisan migrate (3 default migrations)
- [x] git init; first commit "chore(M01): project skeleton"
Done when: php artisan test + pytest -q pass; /health ok on both; no secrets in git

## Phase 1 - MVP: upload -> profile -> ask -> table + chart + summary
### M02 Auth and accounts [ ]
### M03 Job queue and live progress [ ]
### M04 Upload and ingest (CSV/Excel -> ds_{id}) [ ]
### M05 Profiling and data health card [ ]
### M06 Cleaning pipeline + cleaning log [ ]
### M07 Intent understanding (question -> goal) [ ]
### M08 EDA + descriptive analysis [ ]
### M09 Results UI (summary, tables, charts) [ ]

## Phase 2 - Method intelligence
### M10 Method router + validator + plan approval card [ ]
### M11 Hypothesis tests and A/B tests [ ]
### M12 Regression (linear / logistic) [ ]
### M13 Explanations + grounding check [ ]

## Phase 3 - Advanced methods and reports
### M14 Time-series forecast [ ]
### M15 Thematic analysis (text) [ ]
### M16 Clustering / segmentation [ ]
### M17 Report export (PDF / Excel) [ ]

## Phase 4 - Connect and learn
### M18 MySQL connector (read-only) [ ]
### M19 RAG knowledge base [ ]
### M20 Sandbox for custom code [ ]
### M21 History, follow-ups, teams [ ]

## Phase 5 - Platform and launch
### M22 MCP server [ ]
### M23 Hardening, monitoring, deploy [ ]
