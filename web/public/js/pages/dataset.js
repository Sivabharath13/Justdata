// Dataset page: follow the ingest job, reload when the data is ready; example questions fill the form.
import { watchJob } from '../job-progress.js';

const card = document.getElementById('ingest-card');
if (card && card.dataset.jobId && card.dataset.status !== 'failed') {
    const bar = document.getElementById('job-progress');
    const step = document.getElementById('job-step');
    const notice = document.getElementById('job-notice');
    watchJob(Number(card.dataset.jobId), {
        onUpdate(job, { waiting }) {
            bar.value = job.progress;
            step.textContent = job.current_step ?? (waiting ? 'Waiting for the analysis engine…' : 'Queued…');
            if (job.status === 'done') window.location.reload();
            if (job.status === 'failed') notice.textContent = job.error ?? 'We could not read this file.';
        },
        onFatal(message) { notice.textContent = message; },
    });
}

const question = document.getElementById('question');
document.getElementById('examples')?.addEventListener('click', (event) => {
    const button = event.target.closest('button');
    if (!button || !question) return;
    question.value = button.textContent.trim();
    question.focus();
});

document.getElementById('delete-form')?.addEventListener('submit', (event) => {
    if (!window.confirm('Delete this dataset and all its analyses? This cannot be undone.')) {
        event.preventDefault();
    }
});
