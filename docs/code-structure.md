# Code structure

repo/
  CLAUDE.md  PLAN.md  DEVLOG.md
  .claude/   rules/common/  agents/  skills/
  .githooks/pre-commit              pint, ruff, black, both test suites (git config core.hooksPath .githooks)
  docs/      code-structure.md  api-contract.md  schema.sql  adr/
  web/                              Laravel 13 app (PHP 8.5, XAMPP)
    app/Http/Controllers/           Auth, Dataset, Analysis, Report
    app/Http/Requests/              FormRequest validation
    app/Services/                   UploadService, DatasetService, JobService, ExportService
    app/Models/                     User, Dataset, DatasetColumn, AnalysisJob, AnalysisPlan,
                                    AnalysisResult, Chart, Report, CleaningLog
    app/Policies/                   DatasetPolicy, AnalysisJobPolicy (ownership)
    database/migrations/
    resources/views/                layouts/, pages/ (upload, dataset, ask, results, history)
    public/css/app.css
    public/js/                      api.js, charts.js, tables.js, pages/*.js
    routes/web.php  routes/api.php  GET /health -> {"status":"ok","db":bool}
    tests/Feature/                  run on in-memory SQLite (phpunit.xml)
  engine/                           Python analysis service (.venv, Python 3.11)
    app/main.py                     FastAPI: /health, internal endpoints
    app/worker.py                   claims analysis_jobs and runs the pipeline
    app/config.py  app/db.py        settings (pydantic-settings, engine/.env); SQLAlchemy helpers
    app/ingest/                     csv, excel, mysql loaders; header + type detection
    app/profile/                    profiler -> dataset_columns, data health
    app/clean/                      cleaning plan, executor, cleaning_logs
    app/intent/                     question -> goal, target, groups, filters, user_method
    app/router/                     method candidates + validator (verdict + reason)
    app/methods/                    eda, descriptive, hypothesis, regression, forecast, thematic, clustering
    app/charts/                     result -> ECharts JSON spec
    app/report/                     narrative + grounding check
    app/llm/                        client, prompts/, JSON schemas
    app/rag/                        chunks, embeddings, retrieval
    app/sandbox/                    run generated code in Docker (no network)
    app/mcp/                        MCP server (Phase 5)
    tests/  tests/fixtures/

## Pipeline (one analysis)
upload -> job(ingest) -> ds_{id} + profile -> user asks -> job(analyze) -> intent -> router + validator
-> plan saved (awaiting_approval) -> user approves -> clean -> method -> charts -> report + grounding
-> results saved (done) -> web polls status and renders

## Job status values
queued -> running -> awaiting_approval -> running -> done | failed

## Ports (local)
web 8000 (artisan serve) | engine 8001 (uvicorn) | MySQL 3306 (XAMPP)
