// Turns engine chart specs (already ECharts options) into charts. ECharts is loaded as a global by the page.

const PALETTE = ['#2557d6', '#e07b39', '#2a9d8f', '#c44569', '#8e6cc2', '#6c8a3f', '#b58b00', '#5f6b7a'];

export function renderChart(container, { title, spec }) {
    const card = document.createElement('section');
    card.className = 'card chart-card';
    const heading = document.createElement('h2');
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
    chart.setOption({ color: PALETTE, animation: false, ...spec });
    window.addEventListener('resize', () => chart.resize());
    return chart;
}
