// Turns engine chart specs (already ECharts options) into charts themed from the CSS tokens.
// ECharts is loaded as a global by the page.

const PALETTE = ['#6366f1', '#f59e0b', '#10b981', '#ec4899', '#0ea5e9', '#8b5cf6', '#84cc16', '#64748b'];

function token(name) {
    return getComputedStyle(document.documentElement).getPropertyValue(name).trim();
}

function themed(spec) {
    const text = token('--muted');
    const line = token('--border');
    const axis = (value) => (Array.isArray(value) ? value.map(axis) : value && {
        ...value,
        axisLine: { lineStyle: { color: line } },
        axisLabel: { color: text, ...(value.axisLabel ?? {}) },
        splitLine: { lineStyle: { color: line, type: 'dashed' } },
        nameTextStyle: { color: text },
    });
    return {
        color: PALETTE,
        animationDuration: 400,
        textStyle: { fontFamily: token('--font') },
        ...spec,
        xAxis: axis(spec.xAxis),
        yAxis: axis(spec.yAxis),
        legend: spec.legend && { textStyle: { color: text }, ...spec.legend },
        tooltip: { backgroundColor: token('--surface'), borderColor: line, textStyle: { color: token('--text') }, ...(spec.tooltip ?? {}) },
    };
}

export function renderChart(container, { title, spec }) {
    const card = document.createElement('section');
    card.className = 'card chart-card';
    const heading = document.createElement('h3');
    heading.textContent = title;
    const canvas = document.createElement('div');
    canvas.className = 'chart';
    card.append(heading, canvas);
    container.append(card);

    if (!window.echarts) {
        canvas.textContent = 'Charts could not be loaded.';
        return null;
    }
    const chart = window.echarts.init(canvas, null, { renderer: 'canvas' });
    chart.setOption(themed(spec));
    window.addEventListener('resize', () => chart.resize());
    window.addEventListener('beforeprint', () => chart.resize());
    return chart;
}
