// /dev/jobs: start a noop job and show its live progress.
import { api, ApiError } from '../api.js';
import { watchJob } from '../job-progress.js';

const form = document.getElementById('noop-form');
const bar = document.getElementById('job-progress');
const statusText = document.getElementById('job-status');
const stepText = document.getElementById('job-step');
const notice = document.getElementById('job-notice');
const button = form.querySelector('button[type="submit"]');

let stopWatching = () => {};

function show(job, { waiting }) {
    bar.value = job.progress;
    statusText.textContent = `#${job.id} · ${job.status} · ${job.progress}%`;
    stepText.textContent = job.current_step ?? '';
    notice.textContent = job.error ?? (waiting ? 'Waiting for the analysis engine…' : '');
    if (['done', 'failed', 'cancelled'].includes(job.status)) button.disabled = false;
}

function payloadFrom(formElement) {
    const data = new FormData(formElement);
    const failAt = data.get('fail_at_step');
    return {
        steps: Number(data.get('steps')),
        step_ms: Number(data.get('step_ms')),
        fail_at_step: failAt === '' ? null : Number(failAt),
    };
}

form.addEventListener('submit', async (event) => {
    event.preventDefault();
    stopWatching();
    button.disabled = true;
    notice.textContent = '';
    try {
        const { id } = await api(form.action, { method: 'POST', body: payloadFrom(form) });
        stopWatching = watchJob(id, {
            onUpdate: show,
            onFatal: (message) => { notice.textContent = message; button.disabled = false; },
        });
    } catch (error) {
        notice.textContent = error instanceof ApiError ? error.message : 'Could not start the job.';
        button.disabled = false;
    }
});
