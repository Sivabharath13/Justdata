// Data quality suggestions (M24): apply / dismiss / undo a fix and run a re-check.
// Cards are rendered by Blade; this module only toggles them and writes text with textContent.
import { api, ApiError } from './api.js';
import { watchJob } from './job-progress.js';

/** Body for PATCH .../recommendations/{id}. Only a decision and an option key are ever sent. */
export function decisionBody(decision, optionKey) {
    return decision === 'apply' ? { decision, option: optionKey ?? null } : { decision };
}

/** Text shown on a decided card, from the API's recommendation JSON. */
export function outcomeText(recommendation) {
    if (recommendation.status === 'applied') {
        const chosen = recommendation.options.find((option) => option.key === recommendation.chosen_option);
        return `Applied: ${chosen?.label ?? 'fix'}`;
    }
    return recommendation.status === 'dismissed' ? 'Dismissed' : '';
}

/** A short, safe message for a failed request (never the raw server body). */
export function errorText(error) {
    if (!(error instanceof ApiError)) return 'Could not reach the server. Try again.';
    if (error.status === 409) return 'This suggestion was already updated. Refresh the page.';
    if (error.status === 422) return 'Pick one of the offered fixes.';
    if (error.status === 429) return 'Too many changes at once. Wait a minute and try again.';
    if ([401, 419].includes(error.status)) return 'Your session has ended. Please log in again.';
    return 'Something went wrong. Try again.';
}

/** Pending count after a card moves from `before` to `after` status. */
export function nextPendingCount(count, before, after) {
    return Math.max(0, count + (after === 'pending' ? 1 : 0) - (before === 'pending' ? 1 : 0));
}

function showCard(card, recommendation) {
    const pending = recommendation.status === 'pending';
    card.dataset.status = recommendation.status;
    card.querySelector('.rec-pending').hidden = !pending;
    card.querySelector('.rec-decided').hidden = pending;
    card.querySelector('.rec-outcome').textContent = outcomeText(recommendation);
}

async function decide(card, button, countElement) {
    const error = card.querySelector('.rec-error');
    const before = card.dataset.status;
    const option = card.querySelector('input[type=radio]:checked')?.value;
    error.hidden = true;
    button.disabled = true;
    try {
        const recommendation = await api(card.dataset.url, {
            method: 'PATCH', body: decisionBody(button.dataset.decision, option),
        });
        showCard(card, recommendation);
        if (countElement) {
            countElement.textContent = String(nextPendingCount(Number(countElement.textContent), before, recommendation.status));
        }
    } catch (failure) {
        error.textContent = errorText(failure);
        error.hidden = false;
    } finally {
        button.disabled = false;
    }
}

function followCheck(jobId, button, progress) {
    button.disabled = true;
    progress.hidden = false;
    watchJob(jobId, {
        onUpdate(job) {
            progress.textContent = job.current_step ?? 'Waiting for the analysis engine…';
            if (job.status === 'done') {
                window.location.hash = 'fixes';
                window.location.reload();
            } else if (['failed', 'cancelled'].includes(job.status)) {
                progress.textContent = job.error ?? 'The check could not be completed.';
                button.disabled = false;
            }
        },
        onFatal(message) {
            progress.textContent = message;
            button.disabled = false;
        },
    });
}

function setupRecheck() {
    const button = document.getElementById('quality-recheck');
    const progress = document.getElementById('quality-progress');
    if (!button || !progress) return;
    if (button.dataset.jobId) followCheck(Number(button.dataset.jobId), button, progress);
    button.addEventListener('click', async () => {
        button.disabled = true;
        try {
            const { job_id: jobId } = await api(button.dataset.url, { method: 'POST' });
            followCheck(jobId, button, progress);
        } catch (failure) {
            progress.textContent = errorText(failure);
            progress.hidden = false;
            button.disabled = false;
        }
    });
}

export function setupQuality() {
    const panel = document.getElementById('tab-quality');
    if (!panel) return;
    const countElement = document.getElementById('quality-count');
    panel.addEventListener('click', (event) => {
        const button = event.target.closest('button[data-decision]');
        const card = button?.closest('.rec');
        if (card) decide(card, button, countElement);
    });
    document.querySelectorAll('[data-open-tab]').forEach((link) => link.addEventListener('click', () => {
        document.querySelector(`.tab[data-tab="${link.dataset.openTab}"]`)?.click();
    }));
    if (window.location.hash === '#fixes') document.querySelector('.tab[data-tab="tab-quality"]')?.click();
    setupRecheck();
}
