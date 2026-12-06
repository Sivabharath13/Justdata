// Tabs: .tab[data-tab] buttons show the .tab-panel with that id. Charts re-measure when shown.

export function setupTabs(root = document) {
    const tabs = [...root.querySelectorAll('.tabs .tab')];
    tabs.forEach((tab) => tab.addEventListener('click', () => {
        tabs.forEach((other) => {
            const active = other === tab;
            other.classList.toggle('active', active);
            other.setAttribute('aria-selected', String(active));
            const panel = document.getElementById(other.dataset.tab);
            if (panel) panel.hidden = !active;
        });
        window.dispatchEvent(new Event('resize'));
    }));
}
