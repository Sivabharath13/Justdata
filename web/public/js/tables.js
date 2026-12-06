// Renders result tables with DOM APIs only (textContent), so dataset values can never inject HTML.

export function formatCell(value) {
    if (value === null || value === undefined) return '–';
    if (typeof value === 'number') {
        if (!Number.isFinite(value)) return String(value);
        if (Number.isInteger(value)) return value.toLocaleString();
        const abs = Math.abs(value);
        if (abs !== 0 && abs < 0.001) return value.toExponential(2);
        return value.toLocaleString(undefined, { maximumFractionDigits: abs < 1 ? 4 : 2 });
    }
    return String(value);
}

function el(tag, className, text) {
    const node = document.createElement(tag);
    if (className) node.className = className;
    if (text !== undefined) node.textContent = text;
    return node;
}

function buildTable(columns, rows) {
    const wrap = el('div', 'table-wrap');
    const table = el('table', 'data-table');
    const headRow = el('tr');
    columns.forEach((column) => headRow.append(el('th', null, column)));
    const head = el('thead');
    head.append(headRow);
    table.append(head);
    const body = el('tbody');
    rows.forEach((row) => {
        const tr = el('tr');
        row.forEach((value) => tr.append(el('td', typeof value === 'number' ? 'num' : null, formatCell(value))));
        body.append(tr);
    });
    table.append(body);
    wrap.append(table);
    return wrap;
}

/** A collapsible table card: title + row count in the summary, table inside. */
export function renderTable({ title, columns, rows, note }, { open = false } = {}) {
    const details = el('details', 'disclosure');
    details.open = open;
    const summary = el('summary');
    summary.append(el('span', null, title), el('span', 'badge', `${rows.length.toLocaleString()} rows`));
    const body = el('div', 'disclosure-body');
    body.append(buildTable(columns, rows));
    if (note) body.append(el('p', 'muted small', note));
    details.append(summary, body);
    return details;
}
