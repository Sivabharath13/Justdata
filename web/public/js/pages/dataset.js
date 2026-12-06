// Dataset page: follow the ingest job, tabs, fix suggestions, suggestion chips fill the composer, confirm delete.
import { watchJob } from '../job-progress.js';
import { setupTabs } from '../tabs.js';
import { setupQuality } from '../quality.js';

const $ = (id) => document.getElementById(id);

const card = $('ingest-card');
if (card && card.dataset.jobId && card.dataset.status !== 'failed') {
    watchJob(Number(card.dataset.jobId), {
        onUpdate(job, { waiting }) {
            $('job-bar').style.width = `${Math.max(4, job.progress)}%`;
            $('job-step').textContent = job.current_step ?? (waiting ? 'Waiting for the analysis engine to start…' : 'Queued…');
            if (job.status === 'done') window.location.reload();
            if (job.status === 'failed') {
                $('ingest-running').hidden = true;
                $('ingest-failed').hidden = false;
                $('job-notice').textContent = job.error ?? 'Something went wrong while reading it.';
            }
        },
        onFatal(message) {
            $('ingest-running').hidden = true;
            $('ingest-failed').hidden = false;
            $('job-notice').textContent = message;
        },
    });
}

setupTabs();
setupQuality();

const question = $('question');
$('examples')?.addEventListener('click', (event) => {
    const button = event.target.closest('button');
    if (!button || !question) return;
    question.value = button.textContent.trim();
    question.focus();
});

question?.addEventListener('keydown', (event) => {
    if (event.key === 'Enter' && (event.metaKey || event.ctrlKey)) $('ask-form')?.requestSubmit();
});

$('ask-form')?.addEventListener('submit', (event) => {
    const button = event.target.querySelector('button[type=submit]');
    if (button) {
        button.disabled = true;
        button.textContent = 'Starting…';
    }
});

$('delete-form')?.addEventListener('submit', (event) => {
    if (!window.confirm('Delete this dataset and all its analyses? This cannot be undone.')) {
        event.preventDefault();
    }
});
