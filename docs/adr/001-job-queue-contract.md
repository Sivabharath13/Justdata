# ADR 001 - Job queue contract between Laravel and the Python engine

Status: accepted (M03, 2026-12-05). Details of the contract: docs/api-contract.md.

## Context
Laravel (web, auth, storage, UI) must hand long-running work (ingest, analyze, export) to the
Python engine and show live progress. Constraints: solo developer, small budget, macOS + XAMPP,
no Docker, no Redis. Local DB is MariaDB 10.11, production MySQL 8; both support
`SELECT ... FOR UPDATE SKIP LOCKED`. MySQL is the single source of truth. Laravel already has a
`jobs` table (QUEUE_CONNECTION=database). Analyze jobs pause at `awaiting_approval` (M10).
M03 needs a dummy job to prove queued -> running -> done in the browser.

Options considered:
- A. MySQL table `analysis_jobs` polled by a Python worker with SKIP LOCKED (guide design).
  + no new infra, one source of truth, survives restarts, works on both DBs, easy to inspect.
  - polling latency (~0.5-5 s) and idle queries; we must build lease/reaper ourselves (~150 LOC).
  Cost: 0. Effort: low-medium.
- B. Laravel queue + PHP worker calls FastAPI over HTTP. Two queues, long HTTP calls that time
  out, progress needs a second channel, PHP worker process must also run. Cost 0, effort medium,
  more moving parts and failure modes.
- C. Redis (RQ/Celery or Laravel Horizon). Push wake-up and mature retries, but new service to
  install/host/back up, and job state would live outside MySQL. Cost: hosting + ops. Effort medium.

## Decision
Option A. `analysis_jobs` is the ONLY PHP <-> Python channel. Python never reads Laravel's `jobs`
table; engine work is never dispatched through Laravel's queue (it stays for future PHP-only
chores such as mail). FastAPI is not in the job path (health and later internal reads only).

1. Claim: short transaction, worker session in READ COMMITTED (avoids gap locks on INSERTs):
   `SELECT id ... WHERE status='queued' ORDER BY id LIMIT 1 FOR UPDATE SKIP LOCKED`, then
   `UPDATE ... SET status='running', locked_by, locked_at=NOW(), attempts=attempts+1` and COMMIT.
   Work runs outside any transaction.
2. Lease + fencing: `locked_at` is the lease, refreshed every 15 s by a heartbeat thread (own
   connection). Every worker write is `WHERE id=? AND status='running' AND locked_by=?`; 0 rows
   affected = lease lost or cancelled -> stop without writing results.
3. Recovery: each poll loop runs one atomic reaper UPDATE: running jobs with
   `locked_at < NOW() - INTERVAL 120 SECOND` go back to `queued` if attempts < 3, else `failed`
   (`error_code=lease_expired`). Handled exceptions fail immediately (no retry); only crashes retry.
4. All time comparisons use the DB clock (`NOW()`); both connections use session time_zone +00:00.
5. Ownership: PHP inserts rows and does only approve (awaiting_approval -> queued) and cancel
   (queued|awaiting_approval|running -> cancelled). Python owns every other status change and the
   columns progress, current_step, locked_*, attempts, started_at, finished_at, error*. Every
   transition is a compare-and-set UPDATE with the expected current status; check row count.
6. Approval resume: worker writes the plan and sets awaiting_approval (clearing the lease) in one
   transaction. PHP approve = one transaction: `analysis_plans.approved_at=NOW()` + job back to
   `queued`, attempts=0. On claim, an approved plan for the job means "run execution phase".
   No extra status value.
7. Cancellation: `cancelled` status exists now; fencing makes it work for running jobs too.
   Endpoint/UI ships with M10 (reject plan) or M21.
8. Payload: immutable JSON written by PHP, `{"v":1, ...type fields}`; validated per (type, v) by a
   pydantic model; unknown -> failed `invalid_payload`. Columns (type, dataset_id, question) are the
   truth and are not duplicated in payload. No secrets in payload.
9. Errors: `error_code` (fixed list) + `error` (user-safe text, <= 500 chars). Tracebacks only in the
   engine log with the job id, never in the DB or API.
10. Job `type` is VARCHAR(20) backed by enums in code (PHP `JobType`, Python `JobType`), so new types
    need no ALTER. `noop` exists only when APP_ENV is local/testing on BOTH sides (PHP route not
    registered, worker handler not registered otherwise; engine `app_env` defaults to production).
11. `dataset_id` is nullable now; M04 creates `datasets` and adds the FK. Table names are built
    only as `ds_{int}` from the integer column, never from strings.
12. Wake-up: poll with backoff 0.5 s doubling to 5 s (+jitter) when idle, reset after a job.
13. Browser polls `GET /api/jobs/{job}` (in routes/web.php, session auth, AnalysisJobPolicy,
    deny-as-404 for non-owners). No Sanctum.

## Consequences
- No new infrastructure; jobs are visible and debuggable with plain SQL.
- Latency up to ~5 s after idle; acceptable for analysis jobs.
- Workers scale by running more processes; SKIP LOCKED keeps them apart.
- Ingest creates tables with DDL (implicit commit), so M04 must be idempotent: load into
  `ds_{id}_tmp`, then atomic `RENAME TABLE`. Results are written in the same transaction as `done`.
- Same DB user `justdata_app` for web and worker locally. Production: separate web and worker
  users. MySQL cannot grant on table-name wildcards, so M04 should decide whether ds_{id} tables
  live in a separate schema (also helps the read-only sandbox user in M20).

What would change this decision: many concurrent users or a need for sub-second push (add SSE on
top, or move to Redis); PHP and Python on hosts that cannot share the DB (option B); a managed DB
without SKIP LOCKED (fallback: `UPDATE ... SET locked_by=token ... LIMIT 1`, then select by token).
