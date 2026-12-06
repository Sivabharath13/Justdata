# PLAN

Current phase: 6 | Active slice: M24 (AI data quality recommendations; M10 approval card paused, user decision 2026-12-06)
Mode: build the complete end-to-end product first (user decision 2026-12-06); reviews + polish in a later fine-tune pass.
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

### M03 Job queue and live progress [x]
Design fixed by docs/adr/001-job-queue-contract.md + docs/api-contract.md; this is implementation only.
search-first: Laravel Gate/Policy::denyAsNotFound, Eloquent enum casts, ThrottleRequests, SQLAlchemy text()+READ COMMITTED, threading.Event, signal; no Redis/Horizon/Celery/Sanctum, no new packages, no npm.
Security-reviewer: REQUIRED (authz on job polling, DB writes, dev-only routes) before the last commit.
Engine DB tests: database `justdata_test` (create once: root; grant ALL to justdata_app). conftest.py creates/drops `analysis_jobs` from its own DDL string (no PHP needed in CI). Drift guard: PHP test and engine test both assert the same literal column list. Marker `@pytest.mark.db`; fixture skips when unreachable. Tests set DB_DATABASE=justdata_test by building their own engine, never the real DB.
- [x] 1 Migration create_analysis_jobs_table (columns/indexes per api-contract; FK user_id cascade; dataset_id nullable no FK; type VARCHAR(20); status enum default queued; payload json) + mysql `timezone => '+00:00'` in config/database.php. Test: column list, defaults, cascade delete.
- [x] 2 Enums app/Enums/JobType (ingest, analyze, export, noop), JobStatus (+ isTerminal(), isPollingStop()); AnalysisJob model (casts: enums, payload array, datetimes; guarded; hidden payload/locked_*/attempts), AnalysisJobFactory. Test: casts, hidden fields.
- [x] 3 JobService::create(User, JobType, ?datasetId, ?question, array payload): adds v=1, rejects payload > 64 KB, rejects noop unless local/testing; approve() and cancel() as compare-and-set UPDATEs returning bool (409 path). Test: insert, size cap, noop gate, CAS lost race returns false, approve resets attempts.
- [x] 4 AnalysisJobPolicy::view owner only via Response::denyAsNotFound(); registered. Test: owner ok, other user 404, guest redirect/401.
- [x] 5 JobStatusController + GET /api/jobs/{job} in auth group, throttle:120,1, JSON resource with only the documented fields, ISO-8601 UTC "Z". Test: exact key set (no payload/locked_by/locked_at/attempts), non-owner 404, missing 404, 429 after limit, guest 401 JSON.
- [x] 6 DevJobController + routes registered only when app()->environment(['local','testing']): GET /dev/jobs (page), POST /dev/jobs (create noop, steps/step_ms/fail_at_step validated ints, bounded). resources/views/pages/dev/jobs.blade.php (external module script, no inline JS). Test: works in testing; routes absent in production env (re-boot app with env=production).
- [x] 7 public/js/job-progress.js (ES module; uses api.js): poll 1 s, 3 s after 30 s, stop on done/failed/cancelled/awaiting_approval, "Waiting for the analysis engine" when queued > 15 s, renders bar + current_step via textContent (no innerHTML), stops on 404/401, backoff on 429/network error; public/js/pages/dev-jobs.js wires the page. Test: PHP test that page references script and CSP has no inline need; JS logic kept in small pure functions (nextDelay, isStop).
- [x] 8 Engine settings in config.py: app_env (default production), job_lease_seconds=120, job_heartbeat_seconds=15, job_max_attempts=3, job_poll_min_ms=500, job_poll_max_ms=5000, worker_name; .env.example updated. db.py: get_engine(database=None) variant + session init event `SET time_zone='+00:00'` on every connection; claim uses READ COMMITTED. Test: defaults, tz applied (db marker).
- [x] 9 app/jobs/types.py (JobType, JobStatus, ErrorCode, fixed user-safe messages), payloads.py (pydantic per type+v, extra=forbid, noop bounds: steps 1-20, step_ms 0-5000), handlers.py registry (noop registered only if app_env in local/testing). Test: valid/invalid payloads, unknown type/version, noop absent in production.
- [x] 10 app/jobs/queue.py: claim() (SKIP LOCKED, READ COMMITTED, attempts+1, locked_by hostname:pid:rand8), fenced update_progress/complete/fail/set_awaiting (WHERE id AND status='running' AND locked_by; returns rowcount), reap() single UPDATE using NOW(). Tests (db): claim order, two claimers get different jobs, fenced write rejected after reap/cancel, reaper requeues at attempts<3 and fails lease_expired at 3, terminal states never reclaimed.
- [x] 11 app/jobs/heartbeat.py: thread, own connection, locked_at=NOW() every job_heartbeat_seconds, fenced, stops on Event or lost lease and flags it. noop.py: steps loop with progress/current_step, fail_at_step -> handled failure. Test (db): heartbeat refreshes locked_at; lost lease flag set; noop done at progress 100 and fail path stores error_code without traceback.
- [x] 12 app/worker.py: loop reap -> claim -> run -> backoff (0.5 s doubling to 5 s, +-20% jitter, reset after job); SIGINT/SIGTERM set a stop flag: finish or release current job (if mid-job, let it finish within grace, else leave to reaper), exit 0; handler exceptions -> failed `internal` with log traceback + job id; payload/type errors -> unknown_type / invalid_payload. Test: run_once helper end-to-end, backoff function bounds, stop flag exits loop, exception path hides traceback.
- [x] 13 Docs: update code-structure.md/api-contract.md only if drifted; README run notes (worker command) ; DEVLOG entry.
- [~] 14 (partial: engine db tests cover claim/reap/fencing; full browser check deferred to fine-tune) Manual browser check (php artisan serve + worker + /dev/jobs): queued -> running -> done bar; fail_at_step shows safe error; stop worker -> "Waiting for the analysis engine" appears at 15 s; kill -9 worker mid-job -> job requeued ~120 s then done; second user gets 404 on first user's job id; SIGTERM exits cleanly.
- [ ] 15 (deferred to fine-tune pass) Run security-reviewer + code-reviewer; fix findings; both suites + ruff/black/pint green; PLAN -> [x].
Risks: MariaDB vs SQLite differences (checked by db-marked engine tests and manual check); TIMESTAMP zone drift (both sides pinned to +00:00, asserted); lease_expired reaper racing a slow heartbeat (fencing, tested); dev routes leaking to prod (env gate on both sides, tested).
### M04 Upload and ingest (CSV/Excel -> ds_{id}) [x]
- [x] MVP: CSV/Excel upload, encoding + delimiter + header detection, type inference, ds_{id} via tmp+RENAME. Review + polish in fine-tune pass.
### M05 Profiling and data health card [x]
- [x] MVP: semantic types (pii/id/geo/money/free_text/category), issues, 0-100 health score, health card. Review + polish in fine-tune pass.
### M06 Cleaning pipeline + cleaning log [x]
- [x] MVP: working copy only: duplicates, whitespace, missing in used columns; logged. Review + polish in fine-tune pass.
### M07 Intent understanding (question -> goal) [x]
- [x] MVP: rule-based parser (no LLM key yet); LLM can replace parse_question behind Intent. Review + polish in fine-tune pass.
- [x] LLM brain (senior-analyst agent, OpenRouter/Gemini): tools method_guide, past_analyses, validate_method, run_method, run_sql (SQLite copy), run_python (sandbox), make_chart, final_answer; grounding on its text; rule pipeline is the fallback.
- [ ] Ask ONE clarifying question + plan approval pause (needs web UI; with M10).
- [ ] Live check with a real key.
### M08 EDA + descriptive analysis [x]
- [x] MVP: EDA, group breakdowns, trends. Review + polish in fine-tune pass.
### M09 Results UI (summary, tables, charts) [x]
- [x] Redesign: app shell + sidebar, dashboard (stats, drag-drop upload, dataset cards), dataset workspace (ask composer, health gauge, tabs), analysis report (answer, findings, KPIs with plain readings, evidence, method + checks, limitations, prep timeline, code, follow-ups, print/PDF), dark mode.
- [x] MVP: results page: summary, findings, KPIs, tables, ECharts, How we did it tab. Review + polish in fine-tune pass.

## Phase 2 - Method intelligence
### M10 Method router + validator + plan approval card [~]
- [x] Router + validator (suitable / caveats / not_suitable + reason + alternative)
- [ ] Plan approval card (require_approval -> awaiting_approval -> approve/edit)
### M11 Hypothesis tests and A/B tests [~]
- [x] Engine method working end to end (tests vs scipy/known answers)
### M12 Regression (linear / logistic) [~]
- [x] Engine method working end to end (tests vs scipy/known answers)
### M13 Explanations + grounding check [~]
- [x] Engine method working end to end (tests vs scipy/known answers)

## Phase 3 - Advanced methods and reports
### M14 Time-series forecast [~]
- [x] Engine method working end to end (tests vs scipy/known answers)
### M15 Thematic analysis (text) [~]
- [x] Engine method working end to end (tests vs scipy/known answers)
### M16 Clustering / segmentation [~]
- [x] Engine method working end to end (tests vs scipy/known answers)
### M17 Report export (PDF / Excel) [ ]

## Phase 4 - Connect and learn
### M18 MySQL connector (read-only) [ ]
### M19 RAG knowledge base [ ]
### M20 Sandbox for custom code [~]
- [x] Local layer: separate process, empty env, rlimits, timeout, audit hook (no network/shell/secrets).
- [ ] Production layer: container with no network (with M23).
### M21 History, follow-ups, teams [~]
- [x] Settings page: per-user LLM provider/model/key (AES-256-GCM, key shown as last 4), on/off switch; report shows who answered.
- [x] One-click follow-up questions on the report.

## Phase 5 - Platform and launch
### M22 MCP server [ ]
### M23 Hardening, monitoring, deploy [ ]
Carried over from M02 security review:
- [ ] trustProxies(at: [exact LB CIDRs]) when behind a load balancer - never '*'
- [ ] SESSION_SECURE_COOKIE=true in production (HTTPS)
- [ ] Decide on register enumeration ("email taken" message) - accepted for MVP

## Phase 6 - Product enhancements
These are two new planned features added on 2026-12-06. Build them after the current active slices; keep the existing profiling, cleaning, analysis history, and report architecture.

### M24 AI data quality recommendations [~]
Goal: turn the existing M05 profiling and M06 cleaning results into clear, actionable recommendations that users can review and apply.
Design: approved fixes are stored as data and replayed on the in-memory working copy in every analyze job (user decision 2026-12-06); ds_{id} is never written. Branch feat/M24-quality-recommendations (6 commits, not merged).
- [x] Reuse the existing data profiler to identify missing values, duplicate rows, likely incorrect data types, and potential outliers; do not duplicate profiling logic. (profiler stores missing count + numeric share; engine/app/quality/recommend.py reads only the profile)
- [x] Generate plain-language recommendations with evidence (affected column, issue count, and suggested action); use the existing LLM integration for wording where enabled and deterministic rules as the fallback. (wording.py: one call at ingest/re-check, grounded, per-item fallback)
- [~] Show recommendations in the dataset workspace, with an explanation and an explicit user action to apply or dismiss each supported recommendation. (Fix suggestions tab with Apply / Dismiss / Undo / Re-check works; open: shared throttle counter makes Re-check/Apply 429 while jobs are polled; dismissing duplicates is misleading because M06 always drops them)
- [x] Apply approved changes only to the existing working copy, never overwrite the original uploaded dataset; record every applied action in the cleaning log. (approved_<action> entries with real row counts; live: CHECKSUM TABLE ds_5 identical before/after)
- [~] Validate recommendations and actions against the dataset schema and supported cleaning operations; do not automatically change values without user approval. (done: PHP option must be a stored key, engine whitelist + params + column/dtype check, pending never replayed; open: replay order of fill vs drop rows depends on column names, replay does not check action vs issue type)
- [~] Add engine and Laravel tests for detection, recommendation output, apply/dismiss flows, cleaning-log entries, and preservation of the original dataset. (done: pytest 163, artisan 106, node 4; open: no run_ingest/run_analyze test with fixes, preservation not tested through a full analyze job, no cross-route throttle, JobType mirror or CSP test)
- [~] Update docs and DEVLOG.md; run the relevant test suites, lint/format checks, and security review for dataset-changing routes. (done: api-contract, code-structure, schema.sql, DEVLOG, suites + ruff/black/pint green; open: security-reviewer and code-reviewer not run)
Open review findings (2026-12-06, details in DEVLOG):
- [ ] Per-route rate limits (named limiters or prefix) + test across routes
- [ ] Suggestion-building errors must not fail the upload
- [ ] Lock rows in save_recommendations; make the re-check dedupe atomic
- [ ] Replay drop_missing_rows before fill_missing
- [ ] Duplicates suggestion: honest wording, or let dismiss keep duplicates
- [ ] Re-measure all columns after row-removing fixes; no "Unknown" fill for bool columns; mixed-type columns get numeric fill options (today only text fills, numeric fill works only after "convert to numbers")
- [ ] Clear message when approved fixes leave no rows; JS Re-check/stale-id messages; Overview count update
- [ ] Remove unused code (GET index if not needed, touched.add(""), ORDER BY id, check_key cut, _order)
- [ ] Missing tests: ingest/analyze with fixes, engine DDL drift guard, JobType mirror, CSP
- [ ] security-reviewer + code-reviewer; fix findings; merge

### M25 Analysis comparison [ ]
Goal: let users compare two saved analysis reports and understand how their results differ.
- [ ] Allow users to select two analysis reports belonging to datasets and accounts they are authorized to access.
- [ ] Build a comparison view for compatible KPIs and statistical results; clearly identify metrics that cannot be compared because their definitions, units, or source data differ.
- [ ] Display side-by-side values, absolute differences, and percentage changes only when the calculation is valid (handle zero or missing baselines safely).
- [ ] Compare relevant charts where their data structures and axes are compatible; otherwise explain why a chart comparison is unavailable.
- [ ] Use the existing LLM integration to explain grounded differences, while calculating all values in Python and verifying every numeric claim against computed results; provide a rules-based explanation fallback.
- [ ] Add tests for authorization, compatible and incompatible metrics, percentage-change edge cases, chart eligibility, and grounded explanations.
- [ ] Update docs and DEVLOG.md; run the relevant test suites, lint/format checks, and security review.
