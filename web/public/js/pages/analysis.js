// Analysis page: follow the job, then fetch and render the result (summary, KPIs, charts, tables, method).
import { api } from '../api.js';
import { watchJob } from '../job-progress.js';
import { renderChart } from '../charts.js';
import { formatCell, renderTable } from '../tables.js';

const root = document.getElementById('analysis');
const $ = (id) => document.getElementById(id);

function listInto(list, items) {
    list.replaceChildren(...items.map((text) => {
        const li = document.createElement('li');
        li.textContent = text;
        return li;
    }));
}

function renderKpis(metrics) {
    const entries = Object.entries(metrics ?? {}).filter(([, v]) => typeof v === 'number' || typeof v === 'string');
    $('kpis').replaceChildren(...entries.slice(0, 8).map(([key, value]) => {
        const box = document.createElement('div');
        box.className = 'kpi';
        const number = document.createElement('strong');
        number.textContent = formatCell(value);
        const label = document.createElement('span');
        label.textContent = key.replaceAll('_', ' ');
        box.append(number, label);
        return box;
    }));
}

function renderPlan(plan, result) {
    const rows = [
        ['Goal', plan?.goal],
        ['Method', result?.method ?? plan?.chosen_method],
        ['You asked for', plan?.user_method],
        ['Verdict', plan?.verdict],
        ['Why', plan?.reason],
        ['Target', plan?.target_column],
        ['Steps', (plan?.steps ?? []).join(' → ')],
    ].filter(([, value]) => value);
    $('plan').replaceChildren(...rows.flatMap(([term, value]) => {
        const dt = document.createElement('dt');
        dt.textContent = term;
        const dd = document.createElement('dd');
        dd.textContent = String(value);
        return [dt, dd];
    }));
}

function renderMethodTab(data) {
    renderPlan(data.plan, data.result);
    const assumptions = (data.result?.assumptions ?? []).map((a) => `${a.passed ? '✓' : '✗'} ${a.check}: ${a.detail ?? ''}`);
    listInto($('assumptions'), assumptions.length ? assumptions : ['No extra checks needed for this method.']);
    const cleaning = data.cleaning.map((c) => `${c.action}${c.column_name ? ` (${c.column_name})` : ''}: ${c.rows_affected} rows. ${c.detail ?? ''}`);
    listInto($('cleaning'), cleaning.length ? cleaning : ['No cleaning was needed.']);
    $('code').textContent = data.result?.code ?? '';
}

function renderResult(data) {
    $('progress-card').hidden = true;
    $('result').hidden = false;
    $('summary').textContent = data.report?.summary ?? 'The analysis finished.';
    listInto($('findings'), (data.report?.body ?? []).slice(1));
    renderKpis(data.result?.metrics);

    const charts = $('charts');
    charts.replaceChildren();
    data.charts.forEach((chart) => renderChart(charts, chart));
    $('tables').replaceChildren(...(data.result?.tables ?? []).map(renderTable));

    const caveats = [...(data.report?.caveats ?? [])];
    $('caveats-card').hidden = caveats.length === 0;
    listInto($('caveats'), caveats);
    const followUps = data.report?.follow_ups ?? [];
    $('followups-card').hidden = followUps.length === 0;
    listInto($('followups'), followUps);

    renderMethodTab(data);
}

document.querySelector('.tabs')?.addEventListener('click', (event) => {
    const tab = event.target.closest('.tab');
    if (!tab) return;
    document.querySelectorAll('.tab').forEach((t) => t.classList.toggle('active', t === tab));
    document.querySelectorAll('.tab-panel').forEach((panel) => { panel.hidden = panel.id !== tab.dataset.tab; });
    window.dispatchEvent(new Event('resize'));
});

const bar = $('job-progress');
const step = $('job-step');
const notice = $('job-notice');

watchJob(Number(root.dataset.jobId), {
    async onUpdate(job, { waiting }) {
        bar.value = job.progress;
        step.textContent = job.current_step ?? (waiting ? 'Waiting for the analysis engine…' : 'Queued…');
        if (job.status === 'failed') notice.textContent = job.error ?? 'The analysis failed.';
        if (job.status === 'done') {
            try {
                renderResult(await api(root.dataset.resultUrl));
            } catch {
                notice.textContent = 'Could not load the result. Please refresh the page.';
            }
        }
    },
    onFatal(message) { notice.textContent = message; },
});
