// Polls GET /api/jobs/{id} until the job stops (docs/api-contract.md). Reusable by every page that starts a job.
import { api, ApiError } from './api.js';

export const STOP_STATUSES = new Set(['done', 'failed', 'cancelled', 'awaiting_approval']);
export const WAITING_AFTER_MS = 15_000;
const FAST_MS = 1_000;
const SLOW_MS = 3_000;
const SLOW_AFTER_MS = 30_000;
const MAX_RETRY_MS = 30_000;

export function isStopStatus(status) {
    return STOP_STATUSES.has(status);
}

// 1 s for the first 30 s, then 3 s.
export function nextDelay(elapsedMs) {
    return elapsedMs < SLOW_AFTER_MS ? FAST_MS : SLOW_MS;
}

// Doubles on 429 / network errors, capped at 30 s.
export function retryDelay(failures) {
    return Math.min(SLOW_MS * 2 ** Math.max(0, failures - 1), MAX_RETRY_MS);
}

export function isWaitingForEngine(job, elapsedMs) {
    return job.status === 'queued' && elapsedMs >= WAITING_AFTER_MS;
}

const sleep = (ms) => new Promise((resolve) => setTimeout(resolve, ms));

/**
 * @param {number} jobId
 * @param {{onUpdate: (job: object, info: {waiting: boolean}) => void, onFatal: (message: string) => void}} handlers
 * @returns {() => void} call to stop polling
 */
export function watchJob(jobId, { onUpdate, onFatal }) {
    let stopped = false;
    const startedAt = Date.now();

    (async () => {
        let failures = 0;
        while (!stopped) {
            const elapsed = Date.now() - startedAt;
            try {
                const job = await api(`/api/jobs/${encodeURIComponent(jobId)}`);
                failures = 0;
                onUpdate(job, { waiting: isWaitingForEngine(job, elapsed) });
                if (isStopStatus(job.status)) return;
                await sleep(nextDelay(elapsed));
            } catch (error) {
                if (error instanceof ApiError && [401, 403, 404, 419].includes(error.status)) {
                    onFatal(error.status === 404 ? 'Job not found.' : 'Your session has ended. Please log in again.');
                    return;
                }
                failures += 1;
                await sleep(retryDelay(failures));
            }
        }
    })();

    return () => { stopped = true; };
}
