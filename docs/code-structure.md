# Code structure

repo/
  CLAUDE.md  PLAN.md  DEVLOG.md
  .claude/   rules/common/  agents/  skills/
  .githooks/pre-commit              pint, ruff, black, both test suites (git config core.hooksPath .githooks)
  docs/      code-structure.md  api-contract.md  schema.sql  adr/ (001 job queue contract)
  web/                              Laravel 13 app (PHP 8.5, XAMPP)
    app/Http/Controllers/           Auth, Dataset, Analysis, Report, JobStatusController, DataQualityController (M24),
                                    DevJobController (local/testing only: start noop job + demo page)
    app/Http/Requests/              FormRequest validation
    app/Services/                   UploadService, DatasetService, JobService, ExportService, DataQualityService (M24 decisions)
                                    (JobService = the only code that inserts/approves/cancels analysis_jobs)
    app/Enums/                      JobType, JobStatus (backed enums; mirror engine/app/jobs/types.py), RecommendationStatus
    app/Models/                     User, Dataset, DatasetColumn, AnalysisJob, AnalysisPlan,
                                    AnalysisResult, Chart, Report, CleaningLog, DataQualityRecommendation
    app/Policies/                   DatasetPolicy, AnalysisJobPolicy (ownership, deny as 404)
    database/migrations/
    resources/views/                layouts/ (app shell, auth), components/icon, pages/ (dashboard, dataset, analysis report, settings, auth, dev/jobs)
    public/css/app.css
    public/js/                      api.js, job-progress.js (polls /api/jobs/{id}), charts.js (themed), tables.js, tabs.js, report-format.js (metric labels/readings), quality.js (M24 fix suggestions), pages/*.js
    tests/js/                       node --test tests/js/quality.test.mjs (pure JS helpers)
    public/css/app.css              design tokens (light/dark), shell, components, print
    app/Services/LlmSettingsService.php  per-user LLM settings; AES-256-GCM key encryption (engine: app/llm/user_settings.py)
    routes/web.php                  GET /health -> {"status":"ok","db":bool};
                                    GET /api/jobs/{job} (auth group, session; no routes/api.php, no Sanctum)
    tests/Feature/                  run on in-memory SQLite (phpunit.xml)
  engine/                           Python analysis service (.venv, Python 3.11)
    app/main.py                     FastAPI: /health, internal endpoints (not part of the job path)
    app/worker.py                   entry point: python -m app.worker (loop: reap, claim, run, backoff)
    app/jobs/                       queue.py (claim, fenced updates, reaper), heartbeat.py,
                                    types.py (JobType, JobStatus, error codes), payloads.py (pydantic, per type+v),
                                    handlers.py (registry type -> handler), noop.py (local/testing only)
    app/config.py  app/db.py        settings (pydantic-settings, engine/.env); SQLAlchemy helpers
    app/repository.py               all engine SQL for datasets, columns and analysis outputs (bound params)
    app/jobs/ingest.py analyze.py   job handlers; analyze.analyse() is the pure pipeline (testable on a DataFrame)
    app/jobs/quality.py             M24 re-check job + recommendations_for() shared with ingest
    app/ingest/                     csv, excel, mysql loaders; header + type detection
    app/profile/                    profiler -> dataset_columns, data health
    app/clean/                      cleaning plan, executor, cleaning_logs
    app/quality/                    M24: recommend.py (rules from the profile), operations.py (whitelisted fixes,
                                    replayed on the working copy), wording.py (optional grounded AI wording)
    app/intent/                     question -> goal, target, groups, filters, user_method; focus.py: review column + positive/negative rows
    app/router/                     method candidates + validator (verdict + reason)
    app/methods/                    eda, descriptive, hypothesis, regression, forecast, thematic, clustering
    app/charts/                     result -> ECharts JSON spec
    app/report/                     narrative + grounding check
    app/llm/                        LLM brain: client (OpenAI-compatible), prompt, brief (masked profile), tools, sql_tool, knowledge, agent loop
    app/rag/                        chunks, embeddings, retrieval
    app/sandbox/                    runner.py + bootstrap.py: LLM code in a locked-down subprocess (Docker in prod)
    app/methods/registry.py         method name -> function (shared by rules and LLM)
    app/mcp/                        MCP server (Phase 5)
    tests/  tests/fixtures/

## Pipeline (one analysis)
upload -> job(ingest) -> ds_{id} + profile + fix suggestions -> user applies/dismisses fixes ->
user asks -> job(analyze) -> replay approved fixes -> intent -> router + validator
-> plan saved (awaiting_approval) -> user approves (job re-queued) -> clean -> method -> charts
-> report + grounding -> results saved (done) -> web polls status and renders

## Job status values (ADR 001)
queued -> running -> awaiting_approval -> queued (approved) -> running -> done | failed
cancelled: from queued, awaiting_approval or running (PHP only). Laravel's `jobs` table is not used for engine work.

## Ports (local)
web 8000 (artisan serve) | engine 8001 (uvicorn) | MySQL 3306 (XAMPP)
