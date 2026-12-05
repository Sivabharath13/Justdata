# DEVLOG

Newest entry at the top. One entry for every change (every commit). Keep each entry under 10 lines.

## 2026-12-06 01:30 | M03 | feat
What: analysis_jobs queue (ADR 001): JobService, AnalysisJobPolicy (404), GET /api/jobs/{id}, Python worker (SKIP LOCKED claim, fenced writes, heartbeat, reaper, SIGTERM), dev-only noop job + /dev/jobs page with job-progress.js
Why: every analysis runs as a background job with live progress
Files: web/app/{Enums,Services/JobService.php,Policies,Http/Resources}, web/routes/dev.php, engine/app/jobs/*, engine/app/worker.py
Tests: artisan 65 passed | pytest 50 passed (incl. MariaDB justdata_test)
Next: build the full product end-to-end (M04-M09 first), then fine-tune
Gotchas: Model with $guarded=['*'] throws MassAssignmentException in tests (not silent). ruff S608 flags any SQL string building - keep SQL as constants. User asked to defer reviews/manual checks to a fine-tune pass.

## 2026-12-06 00:30 | M02 | feat
What: register/login/logout, dashboard, guest redirect, rate limits, password rules, plan column, security headers
Why: Phase 1 starts with accounts; every later route needs an owner
Files: web/app/Http/{Controllers/Auth,Requests,Middleware/SecurityHeaders.php}, web/routes/web.php, web/resources/views/{layouts,pages}, web/public/{css,js}, 2 migrations
Tests: artisan 37 passed | pytest 3 passed | live smoke on XAMPP OK | security-reviewer PASS
Next: M03 job queue and live progress (architect for the PHP<->Python job contract first)
Gotchas: Laravel 13 CSRF middleware is PreventRequestForgery (also trusts Sec-Fetch-Site: same-origin). utf8mb4_unicode_ci made 'àda@x' = 'ada@x' -> users.email is utf8mb4_bin. ViewErrorBag is an array after a 2nd request in tests: assert with assertSessionHasErrors([field => msg]) + freezeTime(). XAMPP bin has a Perl `head`.

## 2026-12-05 23:30 | M01 | chore
What: created database justdata (utf8mb4) + user justdata_app in XAMPP MariaDB; ran default Laravel migrations
Why: finish Phase 0 Definition of Done
Files: web/.env, engine/.env (both git-ignored)
Tests: artisan 3 passed | pytest 3 passed | live /health web + engine -> {"status":"ok","db":true}
Next: M02 Auth and accounts (planner agent first; security-reviewer required)
Gotchas: XAMPP MySQL must be started from manager-osx.app before migrate/serve

## 2026-12-05 23:00 | M01 | chore
What: project skeleton - Claude Code kit (.claude rules/agents/skills), memory files, docs, Laravel 13 web app, Python 3.11 engine, /health on both, pre-commit hook
Why: Phase 0 of the build guide; everything later builds on this layout
Files: CLAUDE.md, PLAN.md, docs/*, web/app/Http/Controllers/HealthController.php, web/routes/web.php, engine/app/{main,config,db}.py, .githooks/pre-commit
Tests: artisan 3 passed | pytest 3 passed | pint, ruff, black clean
Next: create MySQL db `justdata` + user `justdata_app` in XAMPP, run migrate, first commit; then M02 Auth
Gotchas: XAMPP ships MariaDB 10.11, not MySQL 8 - keep SQL portable (SKIP LOCKED and JSON both work). PHP is not on PATH; use /Applications/XAMPP/xamppfiles/bin. Laravel scaffold's web/CLAUDE.md (Boost install text) was removed. Starlette TestClient needs httpx2, not httpx.

## Template
## YYYY-MM-DD HH:MM | M0X | feat/fix/refactor/test/docs
What: one or two lines on what changed
Why: the reason
Files: main files touched
Tests: e.g. pytest 31 passed | artisan 12 passed
Next: the next step
Gotchas: anything surprising (copy to rules/skills via continuous-learning if it will repeat)
