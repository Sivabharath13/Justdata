# PHP <-> Python contract

Status: final for jobs (ADR 001, M03). Method result and validator shapes below are still drafts
(finalised in M08 and M10).

## Transport
MySQL is the only channel. Laravel inserts a row in `analysis_jobs` (status `queued`).
The Python worker (`python -m app.worker`) claims it with `SELECT ... FOR UPDATE SKIP LOCKED`
(MariaDB 10.6+ / MySQL 8) and reports progress in the same row. The browser polls
`GET /api/jobs/{id}`. Laravel's own `jobs` table / queue is never used for engine work, and the
engine never reads it. FastAPI (port 8001) is not part of the job path.

## analysis_jobs columns and who writes them
| Column | Type | Written by |
|---|---|---|
| id | BIGINT UNSIGNED PK | DB |
| user_id | BIGINT UNSIGNED NOT NULL, FK users ON DELETE CASCADE | PHP (insert) |
| dataset_id | BIGINT UNSIGNED NULL (FK to datasets added in M04) | PHP (insert) |
| type | VARCHAR(20) NOT NULL: ingest, analyze, export, noop (local/testing only) | PHP (insert) |
| question | TEXT NULL | PHP (insert) |
| payload | JSON NULL, `{"v":1,...}`, immutable after insert, max 64 KB | PHP (insert) |
| status | ENUM queued, running, awaiting_approval, done, failed, cancelled; default queued | see table below |
| progress | TINYINT UNSIGNED default 0 (0-100) | Python |
| current_step | VARCHAR(60) NULL, short human text, no data values | Python |
| attempts | TINYINT UNSIGNED default 0 (+1 on each claim; PHP resets to 0 on approve) | Python / PHP approve |
| locked_by | VARCHAR(60) NULL, `hostname:pid:rand8` | Python |
| locked_at | TIMESTAMP NULL, lease; refreshed by heartbeat | Python |
| started_at, finished_at | TIMESTAMP NULL | Python |
| error_code | VARCHAR(40) NULL | Python |
| error | VARCHAR(500) NULL, user-safe message only | Python |
| created_at, updated_at | TIMESTAMP NULL (Python sets updated_at=NOW() on every write) | both |

Indexes: (status, locked_at), (user_id, id), (dataset_id).
Both connections use session `time_zone = '+00:00'`; lease maths uses the DB `NOW()` only.

## Status transitions
| From | To | Who | Guard (compare-and-set) |
|---|---|---|---|
| (new) | queued | PHP JobService | insert |
| queued | running | worker claim | SKIP LOCKED + `status='queued'` |
| running | (progress update) | worker | `status='running' AND locked_by=me` |
| running | awaiting_approval | worker (plan saved in same txn; lease cleared) | `status='running' AND locked_by=me` |
| awaiting_approval | queued | PHP approve (sets analysis_plans.approved_at, attempts=0, same txn) | `status='awaiting_approval'` |
| running | done | worker (results written in same txn; progress=100) | `status='running' AND locked_by=me` |
| running | failed | worker (handled error, no retry) | `status='running' AND locked_by=me` |
| running | queued / failed | reaper (any worker): lease older than 120 s; queued if attempts < 3 else failed `lease_expired` | `status='running' AND locked_at < NOW() - INTERVAL 120 SECOND` |
| queued, awaiting_approval, running | cancelled | PHP cancel (endpoint ships in M10/M21) | expected status |
Terminal: done, failed, cancelled. Zero rows affected = someone else won; worker stops without
writing results, PHP returns 409.

On claim, if the job has an approved plan (`analysis_plans.approved_at IS NOT NULL`), the worker
runs the execution phase; otherwise the planning phase. Progress: planning 0-30, execution 30-100.

## Worker loop
1. Reaper UPDATE (every loop, cheap). 2. Claim in a short READ COMMITTED transaction.
3. No job: sleep 0.5 s doubling to 5 s max (+/-20% jitter); reset after a job.
4. Job: start heartbeat thread (locked_at=NOW() every 15 s, own connection, fenced), validate payload,
   run handler, write terminal state, stop heartbeat. One job per process; scale by processes.
Settings (engine/.env): `app_env` (default production), `job_lease_seconds=120`,
`job_heartbeat_seconds=15`, `job_max_attempts=3`, `job_poll_min_ms=500`, `job_poll_max_ms=5000`.

## Payloads (analysis_jobs.payload)
Versioned per type; unknown type or version -> failed `unknown_type` / `invalid_payload`.
```json
{ "v": 1, "steps": 5, "step_ms": 500, "fail_at_step": null }               // noop
{ "v": 1 }                                                                  // ingest (M04 adds fields)
{ "v": 1, "options": { "require_approval": true, "language": "en" } }       // analyze
{ "v": 1, "format": "pdf" }                                                 // export (M17)
{ "v": 1 }                                                                  // quality (M24 re-check)
```
`noop` exists only when APP_ENV is local/testing on both sides. Secrets (e.g. M18 connection
credentials) are never put in payload; reference them by id. Dataset tables are always `ds_{int}`
built from `analysis_jobs.dataset_id`.

## Error codes
`unknown_type`, `invalid_payload`, `dataset_not_found`, `ingest_failed`, `analysis_failed`,
`lease_expired`, `internal`. `error` is a fixed user-safe sentence per code (plus job id for
`internal`). Tracebacks go to the engine log with the job id; never to the DB or the browser.

## GET /api/jobs/{job} (browser polling)
Defined in routes/web.php inside the `auth` group (session cookie, no Sanctum), `throttle:120,1`.
`AnalysisJobPolicy::view` = owner only; non-owners get 404 (`denyAsNotFound`).
```json
{
  "id": 812, "type": "analyze", "status": "running",
  "progress": 40, "current_step": "Checking data quality",
  "error_code": null, "error": null,
  "created_at": "2026-12-05T10:00:00Z", "started_at": "2026-12-05T10:00:01Z",
  "finished_at": null, "updated_at": "2026-12-05T10:00:09Z"
}
```
Never exposed: payload, locked_by, locked_at, attempts. Browser polls every 1 s, every 3 s after
30 s; stops on done, failed, cancelled or awaiting_approval. If queued for more than 15 s, the UI
shows "Waiting for the analysis engine".

## Data quality recommendations (M24)
Table `data_quality_recommendations` (docs/schema.sql). The engine writes rows at ingest and in the
`quality` job, in the same transaction as the profile. A re-check replaces pending rows and keeps
applied/dismissed ones (it refreshes only their wording and evidence). PHP writes only the
decision: status, chosen_option, decided_at, decided_by. Applied rows are replayed on the
in-memory working copy at the start of every analyze job, in the fixed order convert_to_number ->
drop_duplicate_rows -> drop_column -> fill_missing / drop_missing_rows -> cap_outliers. ds_{id}
is never written. Each replayed fix is logged in that job's cleaning_logs as `approved_<action>`
with its real row count, or as `approved_fix_skipped` when it no longer fits the data.

All routes are in the `auth` group. `DatasetPolicy::view` applies (non-owner -> 404).
- `GET /api/datasets/{dataset}/recommendations` (throttle 60/min) -> `{"data": [rec, ...]}`
- `PATCH /api/datasets/{dataset}/recommendations/{recommendation}` (throttle 60/min, scopeBindings:
  a recommendation of another dataset -> 404).
  - Body: `{"decision": "apply|dismiss|reset", "option": "<key>"}`. `option` is required for apply and
    must be one of the stored option keys.
  - Responses: 200 rec; 409 when the status changed meanwhile (apply/dismiss need pending, reset
    needs applied/dismissed); 422 when invalid, or when applying an information-only note.
- `POST /api/datasets/{dataset}/quality-checks` (throttle 10/min) -> 202 `{"job_id": n}`. Returns the
  active queued/running quality job if there is one. 422 if the dataset is not ready.
```json
{ "id": 4, "issue_type": "missing", "column_name": "price", "severity": "low",
  "title": "Missing values in price", "explanation": "...",
  "evidence": { "count": 8, "pct": 18.6, "rows": 43, "estimated": false },
  "options": [ { "key": "fill_median", "label": "Fill with the median" } ],
  "suggested_option": "fill_median", "chosen_option": null, "worded_by": "rules",
  "status": "pending", "decided_at": null }
```
Options expose only key + label; action and params stay server-side.

## Standard method result (every app/methods/* function) - draft
```json
{
  "method": "linear_regression",
  "tables":  [{ "title": "Coefficients", "columns": ["term","coef","p_value","ci_low","ci_high"], "rows": [] }],
  "charts":  [{ "type": "scatter", "title": "Discount vs sales", "x": "discount", "y": "sales", "data_ref": "t0" }],
  "metrics": { "r2": 0.41, "n": 1240 },
  "assumptions": [{ "check": "normal_residuals", "passed": false, "detail": "skewed; log(sales) used" }],
  "warnings": ["Association, not proof of cause"],
  "code": "statsmodels.OLS(np.log(sales), X).fit()"
}
```

## Validator verdict - draft
```json
{
  "user_method": "linear_regression",
  "verdict": "caveats",
  "reason": "Target is numeric and n=1240 is enough, but residuals are skewed.",
  "chosen_method": "linear_regression_log_target",
  "alternative": "spearman_correlation"
}
```

## Method selection matrix
| Question goal | Data needed | Technique |
|---|---|---|
| What is happening? | Any | EDA + descriptive (always runs first) |
| Is A different from B? / Did the change work? | Numeric + group column | Hypothesis test (t-test, Welch, Mann-Whitney, chi-square, ANOVA) |
| Did version A beat B? (randomised) | Experiment data | A/B test with sample-size check |
| What drives Y? How does X affect Y? | Numeric target | Linear regression |
| Same, yes/no outcome | Binary target | Logistic regression |
| Predict next months | Date + numeric | Time-series forecast |
| What are customers saying? | Text column | Thematic analysis |
| Group my customers | Several numeric columns | Clustering (K-means) |
