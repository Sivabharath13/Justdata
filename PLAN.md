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
### M02 Auth and accounts [x]
search-first: Laravel built-in Auth/Hash/RateLimiter/Password::defaults; no Breeze/Fortify/Sanctum, no new packages, no npm.
- [x] 1 Migration add_plan_to_users_table (plan VARCHAR(30) default 'free'; not fillable)
- [x] 2 Password::defaults (min 12, mixed case, numbers; uncompromised in prod) + max 72 bytes (bcrypt limit)
- [x] 3 Rate limits: login 5 fails/min per transliterated email+IP (LoginRequest) + 20/min IP backstop; register 5/min/IP
- [x] 4 Layout (csrf meta, nav, logout form), public/css/app.css, public/js/api.js
- [x] 5 Register: RegisterRequest + RegisterController, login + session regenerate
- [x] 6 Login: LoginRequest::authenticate, generic failure message, intended redirect
- [x] 7 Logout (POST, invalidate + regenerate token), dashboard, / -> dashboard, welcome view removed
- [x] 8 CSRF (Laravel 13 PreventRequestForgery) 419 test; session cookie flags in .env.example
- [x] 9 Review fixes: NormalizesEmail trait (array email -> 422), users.email utf8mb4_bin (accent lockout bypass), SecurityHeaders middleware (CSP, X-Frame-Options, nosniff, Referrer-Policy)
- [x] 10 Tests: artisan 37 passed; live smoke on XAMPP; security-reviewer PASS; code-reviewer findings fixed
Policies: DatasetPolicy (M04) and AnalysisJobPolicy (M03) go in app/Policies; every dataset/job route calls authorize().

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
Carried over from M02 security review:
- [ ] trustProxies(at: [exact LB CIDRs]) when behind a load balancer - never '*'
- [ ] SESSION_SECURE_COOKIE=true in production (HTTPS)
- [ ] Decide on register enumeration ("email taken" message) - accepted for MVP
