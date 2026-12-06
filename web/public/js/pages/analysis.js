// Analysis report: follow the job, then render the report. All data goes in via textContent (never innerHTML).
import { api } from '../api.js';
import { watchJob } from '../job-progress.js';
import { renderChart } from '../charts.js';
import { renderTable } from '../tables.js';
import { confidence, formatMetric, humanize, methodName, pickMetrics, readMetric } from '../report-format.js';

const root = document.getElementById('analysis');
const $ = (id) => document.getElementById(id);
const SVG = 'http://www.w3.org/2000/svg';
const ICON_PATHS = { check: 'M20 6 9 17l-5-5', alert: 'M12 3 2 20h20zM12 10v4M12 17.5v.01', x: 'M18 6 6 18M6 6l12 12' };

function el(tag, className, text) {
    const node = document.createElement(tag);
    if (className) node.className = className;
    if (text !== undefined && text !== null) node.textContent = text;
    return node;
}

function icon(name) {
    const svg = document.createElementNS(SVG, 'svg');
    svg.setAttribute('viewBox', '0 0 24 24');
    svg.setAttribute('class', 'icon');
    svg.setAttribute('aria-hidden', 'true');
    const path = document.createElementNS(SVG, 'path');
    path.setAttribute('d', ICON_PATHS[name]);
    svg.append(path);
    return svg;
}

function chip(text, className = 'chip', iconName = null) {
    const node = el('span', className);
    if (iconName) node.append(icon(iconName));
    node.append(document.createTextNode(text));
    return node;
}

function renderHero(data) {
    const report = data.report ?? {};
    const plan = data.plan ?? {};
    $('summary').textContent = report.summary ?? 'The analysis finished.';
    const failed = (data.result?.assumptions ?? []).filter((a) => !a.passed).length;
    const level = confidence({ verdict: plan.verdict, grounded: report.grounding_passed !== false, failedChecks: failed });

    const meta = $('hero-meta');
    meta.replaceChildren();
    const conf = el('span', `confidence ${level.level}`);
    const dots = el('span', 'dots');
    dots.append(el('i'), el('i'), el('i'));
    conf.append(dots, document.createTextNode(level.label));
    meta.append(conf);
    if (report.answered_by) {
        const ai = report.answered_by.startsWith('AI analyst');
        meta.append(chip(report.answered_by, ai ? 'badge badge-primary' : 'badge'));
    }
    const method = data.result?.method ?? plan.chosen_method;
    if (method) meta.append(chip(methodName(method), 'badge'));
    meta.append(report.grounding_passed === false
        ? chip('Some statements removed: numbers could not be verified', 'badge badge-warning', 'alert')
        : chip('Every number verified against your data', 'badge badge-success', 'check'));
}

function renderFindings(report) {
    const findings = (report?.body ?? []).slice(1);
    $('findings-block').hidden = findings.length === 0;
    $('findings').replaceChildren(...findings.map((text) => el('li', null, text)));
}

function renderKpis(metrics) {
    const picked = pickMetrics(metrics);
    $('kpis-block').hidden = picked.length === 0;
    $('kpis').replaceChildren(...picked.map(([key, value]) => {
        const reading = readMetric(key, value);
        const box = el('div', `kpi${reading === 'Statistically significant' ? ' good' : ''}`);
        box.append(el('strong', null, formatMetric(key, value)), el('span', null, humanize(key)));
        if (reading) box.append(el('span', 'small', reading));
        return box;
    }));
}

function renderEvidence(data) {
    const charts = $('charts');
    charts.replaceChildren();
    charts.classList.toggle('two', data.charts.length > 1);
    data.charts.forEach((chart) => renderChart(charts, chart));
    const tables = data.result?.tables ?? [];
    $('tables').replaceChildren(...tables.map((table, index) => renderTable(table, { open: index === 0 && data.charts.length === 0 })));
    $('evidence-block').hidden = data.charts.length === 0 && tables.length === 0;
}

function renderPlan(plan, result) {
    const rows = [
        ['Method', methodName(result?.method ?? plan?.chosen_method)],
        ['Why', plan?.reason],
        ['You asked for', plan?.user_method ? methodName(plan.user_method) : null],
        ['Fit', { suitable: 'Suitable for this data', caveats: 'Suitable, with caveats', not_suitable: 'Your choice did not fit; replaced' }[plan?.verdict]],
        ['Focus', plan?.target_column],
        ['Steps', (plan?.steps ?? []).join(' → ')],
    ].filter(([, value]) => value);
    $('plan').replaceChildren(...rows.flatMap(([term, value]) => [el('dt', null, term), el('dd', null, String(value))]));
}

function renderChecks(assumptions) {
    const items = assumptions.length ? assumptions : [{ check: 'No extra checks needed', passed: true, detail: 'This method has no statistical assumptions to test.' }];
    $('assumptions').replaceChildren(...items.map((a) => {
        const li = el('li', a.passed ? 'pass' : 'fail');
        const mark = el('span', 'mark');
        mark.append(icon(a.passed ? 'check' : 'alert'));
        const text = el('div');
        text.append(el('strong', null, humanize(a.check ?? '')), el('span', null, a.detail ?? ''));
        li.append(mark, text);
        return li;
    }));
}

function renderCaveats(caveats) {
    $('caveats-card').hidden = caveats.length === 0;
    $('caveats').replaceChildren(...caveats.map((text) => {
        const li = el('li');
        li.append(icon('alert'), el('span', null, text));
        return li;
    }));
}

function renderCleaning(cleaning) {
    const steps = cleaning.length ? cleaning : [{ action: 'no_cleaning', rows_affected: 0, detail: 'No cleaning was needed.' }];
    $('cleaning').replaceChildren(...steps.map((step) => {
        const li = el('li');
        const title = `${humanize(step.action)}${step.column_name ? ` · ${step.column_name}` : ''}`;
        li.append(el('strong', null, title), el('div', 'muted small', `${step.detail ?? ''}${step.rows_affected ? ` (${Number(step.rows_affected).toLocaleString()} rows)` : ''}`));
        return li;
    }));
}

function renderFollowUps(followUps) {
    const box = $('followups');
    if (!box) return;
    box.replaceChildren(...followUps.map((text) => {
        const button = el('button', 'suggestion', text);
        button.type = 'button';
        button.addEventListener('click', () => {
            $('question').value = text;
            $('ask-form').requestSubmit();
        });
        return button;
    }));
}

function renderResult(data) {
    $('progress-card').hidden = true;
    $('result').hidden = false;
    $('report-actions').hidden = false;
    renderHero(data);
    renderFindings(data.report);
    renderKpis(data.result?.metrics);
    renderEvidence(data);
    renderPlan(data.plan, data.result);
    renderChecks(data.result?.assumptions ?? []);
    renderCaveats(data.report?.caveats ?? []);
    renderCleaning(data.cleaning ?? []);
    const code = data.result?.code ?? '';
    $('code-block').hidden = code.trim() === '';
    $('code').textContent = code;
    renderFollowUps(data.report?.follow_ups ?? []);
}

function summaryText() {
    const lines = [$('summary').textContent, ...[...$('findings').children].map((li, i) => `${i + 1}. ${li.textContent}`)];
    return lines.join('\n');
}

$('print-report')?.addEventListener('click', () => {
    document.querySelectorAll('details.disclosure').forEach((d) => { d.open = true; });
    window.print();
});
$('copy-summary')?.addEventListener('click', async (event) => {
    const button = event.currentTarget;
    try {
        await navigator.clipboard.writeText(summaryText());
        button.lastChild.textContent = 'Copied';
    } catch {
        button.lastChild.textContent = 'Copy failed';
    }
    setTimeout(() => { button.lastChild.textContent = 'Copy summary'; }, 1800);
});
$('ask-form')?.addEventListener('submit', (event) => {
    const button = event.target.querySelector('button[type=submit]');
    if (button) button.disabled = true;
});

function showProgress(job, waiting) {
    $('job-bar').style.width = `${Math.max(4, job.progress)}%`;
    $('job-step').textContent = job.current_step ?? (waiting ? 'Waiting for the analysis engine to start…' : 'Queued…');
    const steps = [...document.querySelectorAll('#steps li')];
    const current = steps.filter((li) => job.progress >= Number(li.dataset.at)).length - 1;
    steps.forEach((li, index) => {
        li.classList.toggle('done', index < current);
        li.classList.toggle('current', index === current);
    });
}

function showFailure(message) {
    $('job-failed').hidden = false;
    $('job-notice').textContent = message;
    document.querySelector('#progress-card .spinner')?.setAttribute('hidden', '');
}

watchJob(Number(root.dataset.jobId), {
    async onUpdate(job, { waiting }) {
        showProgress(job, waiting);
        if (job.status === 'failed') showFailure(job.error ?? 'The analysis failed.');
        if (job.status === 'done') {
            try {
                renderResult(await api(root.dataset.resultUrl));
            } catch {
                showFailure('Could not load the result. Please refresh the page.');
            }
        }
    },
    onFatal: showFailure,
});
