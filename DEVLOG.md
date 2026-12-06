# DEVLOG

Newest entry at the top. One entry for every change (every commit). Keep each entry under 10 lines.

## 2026-12-06 14:33 | M24 | docs
What: self-review of the M24 branch (6 commits; 44 files: 21 new, 23 modified) against the approved plan, no code changed; PLAN M24 boxes set to what is really done. security-reviewer + code-reviewer NOT run yet
Tests: pytest 163 passed | artisan 106 passed | node --test tests/js/quality.test.mjs 4 passed | ruff, black, pint clean
Bugs (open): (1) all `throttle:N,1` routes share one per-user counter -> /api/jobs polling makes Re-check (10/min) and Apply/Dismiss (60/min) 429 (hit live); (2) a suggestion-building error fails the whole upload as "We could not read this file"; (3) Re-check racing an Apply can hit the unique key or deadlock in save_recommendations (no row lock, recheck dedupe not atomic); (4) fill_missing and drop_missing_rows share replay order 3, so results depend on column names; (5) other columns' missing_pct/n_unique go stale after row-removing fixes, filled int columns become "float"; (6) "Unknown"/mode fill offered for bool columns; (7) M06 always drops duplicates, so dismissing that suggestion does not keep them; (8) "no rows to analyse" hides that approved fixes emptied the data; (9) JS: Re-check 422 shows the Apply message, stale id after re-check shows a generic error, Overview fix count not updated
Validation/security (no blockers): replay does not check action vs issue type (safe only because options are server-generated); wording prompt column names not length-capped; Re-check can spend the server's default LLM key; CSV header names reach the prompt (output is grounded, capped, escaped)
Unneeded code: GET recommendations index (page renders server-side), touched.add(""), redundant ORDER BY id, unreachable check_key[:220], unused _order
Test gaps: no run_ingest/run_analyze test with recommendations/fixes; ds_{id} preservation shown at replay level + live checksum only; engine DDL not checked against the migration; no cross-route throttle, JobType mirror or CSP test (last two were in the plan)
Next: fix 1, 2, 3, 4, 7 test-first (user to confirm scope), then the two reviews and merge
Gotchas: Laravel ThrottleRequests keys numeric limits by user id only (no route, no limit) - use named limiters or a per-route prefix

## 2026-12-06 14:20 | M24 | docs
What: api-contract (recommendation routes, quality payload, replay order), code-structure (app/quality, quality job, quality.js, tests/js), PLAN M24 checkboxes; live end-to-end check on XAMPP
Why: close M24 build items; reviews wait for the fine-tune pass (user preference)
Files: docs/api-contract.md, docs/code-structure.md, PLAN.md
Tests: live: messy CSV (43 rows) -> 8 suggestions; applied 4, dismissed 1, undo 1; 409 + 422 paths; analysis log shows approved_* fixes with real counts; CHECKSUM TABLE ds_5 identical before/after; re-check kept all 5 decisions (the first Re-check POST got 429 from the shared throttle counter, see review)
Next: security-reviewer + code-reviewer on the branch (fine-tune pass), then merge; M25 analysis comparison
Gotchas: restart the worker after engine changes - a long-running worker keeps the old code and would reject `quality` jobs

## 2026-12-06 14:16 | M24 | feat
What: "Fix suggestions" tab in the dataset workspace (severity, evidence, option radios, Apply / Dismiss / Undo, Re-check with live progress) + JSON API: list, decide (CAS, 409 on race), re-check (one active quality job per dataset); JobType::Quality
Why: users review and approve each fix explicitly; only a decision + option key is sent, actions/params stay server-side
Files: web DataQualityController, DecideRecommendationRequest (authorize first -> 404 before any 422), DataQualityService, DataQualityRecommendation (+ factory, resource), RecommendationStatus, routes (scopeBindings), datasets/show.blade.php, public/js/quality.js, app.css
Tests: artisan 106 passed (DataQualityTest: guest 401, other user 404, foreign recommendation 404, 422s, 409, rate limit, ds table untouched, escaping) | node --test tests/js/quality.test.mjs 4 passed | pytest 163 passed
Next: docs (code-structure, api-contract), live end-to-end check, security-reviewer + code-reviewer
Gotchas: PHPUnit 12 ignores @dataProvider doc comments - use #[DataProvider]. freezeTime() keeps microseconds the DB drops; use freezeSecond() when comparing stored timestamps

## 2026-12-06 14:12 | M24 | feat
What: ingest now builds + (optionally AI-) words recommendations and saves them in the same transaction as the profile; new `quality` job type re-profiles the stored ds_{id} (read only) and refreshes pending recommendations, keeping decisions
Why: every new upload gets suggestions; "Re-check" and pre-M24 datasets use the quality job
Files: engine/app/jobs/{quality.py (new), ingest.py, types.py, payloads.py, handlers.py}, app/repository.py (sheet_name on DatasetRow)
Tests: pytest 163 passed (quality payload, handler registered in production, re-check finds what ingest found)
Next: Laravel model/service/routes for apply, dismiss, undo and re-check (+ JobType::Quality)
Gotchas: MySQL returns bool columns as 0/1 - restore_types must run before re-profiling or bools look numeric

## 2026-12-06 14:09 | M24 | feat
What: optional AI wording for recommendations - one LLM call rewrites titles/explanations only; numbers must pass grounding_check; personal-data notes and names that masking changes are never sent; any failure keeps the rules wording per item
Why: M24 "use the existing LLM integration for wording where enabled, rules as the fallback"
Files: engine/app/quality/wording.py (new), app/llm/client.py (no tools/tool_choice on plain calls), tests/quality/test_wording.py
Tests: pytest 160 passed | ruff + black clean
Next: generate recommendations in the ingest job and a new quality (re-check) job
Gotchas: OpenAI-compatible APIs reject tool_choice when no tools are sent - the client now omits both for plain calls

## 2026-12-06 14:08 | M24 | feat
What: whitelisted fix operations (fill missing, drop rows/column, drop duplicates, convert to number, cap outliers) replayed in a fixed order on the in-memory working copy in every analyze job; steps that no longer fit are skipped and logged; data_quality_recommendations table + repository save/load
Why: M24 "recipe" working copy (user decision): approved fixes shape analyses, ds_{id} is only read
Files: engine/app/quality/operations.py (new), app/jobs/analyze.py, app/repository.py, app/clean/cleaner.py (shared duplicate drop), app/ingest/types.py (to_numeric public); web migration create_data_quality_recommendations_table; docs/schema.sql
Tests: pytest 147 passed (incl. MariaDB: re-check keeps decisions, ds_{id} unchanged after replay) | artisan 85 passed
Next: LLM wording + generating recommendations in the ingest and quality jobs
Gotchas: NaN != NaN is True in pandas - mask with notna() when counting changed values

## 2026-12-06 14:03 | M24 | feat
What: data quality recommendation rules (duplicates, missing, mixed types, outliers, constant, personal data) built only from the stored profile; profiler now also stores per-column missing count, numeric share and the sample size
Why: M24 step 1 - turn M05 profile facts into structured recommendations with evidence and fixed options
Files: engine/app/quality/recommend.py (new), app/profile/profiler.py, tests/quality/test_recommend.py
Tests: pytest 127 passed | ruff + black clean
Next: whitelisted fix operations + replay of approved fixes in the analyze job
Gotchas: evenly spaced integer test columns are profiled as a running-number id and get no value fixes - use irregular values in fixtures

## 2026-12-06 08:30 | M15/M21 | fix
What: themes question on BA reviews gave countries/months: rules read the `name` column, ignored "positive", and kept scraped bylines/form fields. Now: review-like text column, positive/negative focus (recommend yes/no or rating), phrases + score gaps vs the rest, boilerplate/leak removal ("Recommendedyes"). LLM: provider error text shown (key-free), max_tokens sent, dict/list python results become tables, retired model suggestions replaced, answered_by widened to 300
Why: user report showed wrong output; the saved model google/gemini-2.5-flash was retired on OpenRouter (HTTP 404) so the rules answered
Files: engine app/intent/focus.py (new), parser.py, router.py, methods/thematic.py, llm/{client,tools,user_settings}.py, config.py; web config/llm.php, settings view, migration widen answered_by
Tests: pytest 114 passed (test_thematic.py new; http_error_reason; result_frame) | artisan 85 passed | live: rules on BA -> positive reviews stand out for good/crew/friendly/comfortable, value_for_money 4.11 vs 1.51; AI analyst live on nemotron-3.5-super-vl:free answered with grounded text
Next: user picks a working model in Settings; clarify + plan approval pause
Gotchas: OpenRouter reserves credit for max_tokens (default 65k) -> 402 on small balances. Free-tier keys only run :free models, which rate-limit (429).

## 2026-12-06 07:00 | M09/M21 | feat
What: UI redesign (app shell + sidebar, dashboard with stats and drag-drop upload, dataset workspace, analysis report page with answer, findings, KPIs + plain readings, evidence, method/checks, limitations, prep timeline, code, follow-ups, print/PDF, dark mode) and a Settings page for per-user LLM provider/model/API key
Why: user asked for a world-class UI, a meaningful report, and model/key settings in the app
Files: web/public/css/app.css, layouts/{app,auth}, components/icon, pages/*, public/js/{charts,tables,tabs,report-format}.js + pages/*.js; SettingsController, UpdateLlmSettingsRequest, LlmSettingsService, UserLlmSetting, 2 migrations (user_llm_settings, reports.answered_by), config/llm.php; engine app/llm/user_settings.py, analyze.py answered_by
Tests: artisan 85 passed (SettingsTest: encryption at rest, last-4 only, keep/remove key, validation, per-user) | pytest 105 passed (PHP->Python AES-GCM vector) | live: e2e upload->ask->report 200, settings save -> engine decrypts
Next: clarifying question + plan approval pause; live test with a real key; fine-tune pass (security-reviewer on settings/keys)
Gotchas: table.append(x).append(y) fails (append returns undefined) - was a latent bug in tables.js. Key encryption binds AAD "user:{id}" so a ciphertext copied to another row will not decrypt.

## 2026-12-06 05:00 | M07/M20 | feat
What: LLM brain - senior-analyst agent (user's system prompt) over OpenAI-compatible API (OpenRouter or Gemini). Tools: method_guide (knowledge), past_analyses (memory), validate_method, run_method (tested stats), run_sql (SELECT-only on in-memory SQLite copy), run_python (sandbox), make_chart, final_answer. Grounding check on its text. Rule pipeline is the fallback (no key / API error / bad answer).
Why: user wants the LLM as the brain that uses tools, with code computing every number
Files: engine/app/llm/{client,prompt,brief,tools,sql_tool,knowledge,agent}.py, engine/app/sandbox/{runner,bootstrap}.py, engine/app/methods/registry.py, analyze.py, repository.get_past_analyses, config + .env.example
Tests: pytest 101 passed (scripted fake LLM: tool loop, validator, grounding drops invented numbers, PII hidden, SQL guard, sandbox blocks network/.env/shell/writes/loops)
Next: clarifying question + plan approval pause (web), live test once LLM_API_KEY is set
Gotchas: audit-hook `import` events do not fire for already-loaded modules - block the actions (socket.*, subprocess.*) not just imports. RLIMIT_AS is not enforced on macOS.

## 2026-12-06 03:30 | M04 | fix
What: ingest sizes each multi-row INSERT from the widest row and @@max_allowed_packet instead of a fixed 1,000 rows
Why: a 1,000-row reviews CSV built one INSERT over XAMPP's 1 MB packet limit; MySQL dropped the connection (job #4)
Files: engine/app/ingest/store.py, engine/tests/test_ingest.py
Tests: pytest 81 passed | real file loaded into a throwaway table: 1,000 rows in batches of 62
Gotchas: XAMPP MariaDB defaults max_allowed_packet to 1 MB; the real error is hidden behind SQLAlchemy's PendingRollbackError

## 2026-12-06 03:00 | M04-M16 | feat
What: end-to-end MVP - upload CSV/Excel -> ingest job (ds_{id}) -> profile + health card -> ask a question -> rule-based intent -> method router/validator -> cleaning log -> method (descriptive, t-test/ANOVA/non-parametric, chi-square, linear/logistic regression, correlation, forecast, k-means, thematic) -> ECharts specs -> grounded report -> results page
Why: user asked for the complete product end to end first, fine-tune later
Files: engine/app/{ingest,profile,clean,intent,router,methods,charts,report}, engine/app/jobs/{ingest,analyze}.py, engine/app/repository.py; web Dataset/Analysis controllers, DatasetService, 2 migrations, 7 models, pages/datasets + pages/analyses, public/js/{tables,charts}.js, vendor echarts 5.6.1; samples/
Tests: pytest 79 passed | artisan 79 passed | ruff/black/pint clean | live run: register -> upload sales.csv -> ask -> ANOVA result + chart + summary
Next: M10 plan approval card, M17 exports, then M18-M23; fine-tune pass (security-reviewer, code-reviewer, manual browser checks)
Gotchas: csv.Sniffer fails on short files with title lines - score each delimiter by consistent width instead. Percent + int mix in pandas needs Float64 before where(). Never-negative forecasts: drop the trend instead of clipping to 0. ruff E501 ignored (black owns line length).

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
