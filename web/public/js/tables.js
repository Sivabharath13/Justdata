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

export function renderTable({ title, columns, rows, note }) {
    const card = el('section', 'card');
    card.append(el('h2', null, title));
    const wrap = el('div', 'table-wrap');
    const table = el('table', 'data-table');
    const headRow = el('tr');
    columns.forEach((column) => headRow.append(el('th', null, column)));
    table.append(el('thead')).append(headRow);
    const body = el('tbody');
    rows.forEach((row) => {
        const tr = el('tr');
        row.forEach((value) => tr.append(el('td', typeof value === 'number' ? 'num' : null, formatCell(value))));
        body.append(tr);
    });
    table.append(body);
    wrap.append(table);
    card.append(wrap);
    if (note) card.append(el('p', 'muted small', note));
    return card;
}
