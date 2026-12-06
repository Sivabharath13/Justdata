// Pure helpers for the report page: metric labels, number formatting, confidence. Tested-friendly (no DOM).

const LABELS = {
    p_value: 'p-value', f_p_value: 'Model p-value', r_squared: 'R² (variance explained)',
    adj_r_squared: 'Adjusted R²', pseudo_r_squared: 'Pseudo R²', accuracy: 'Accuracy',
    positive_rate: 'Positive rate', cohens_d: "Effect size (Cohen's d)", rank_biserial: 'Effect size (rank-biserial)',
    eta_squared: 'Effect size (η²)', epsilon_squared: 'Effect size (ε²)', cramers_v: "Association (Cramér's V)",
    r: 'Correlation (r)', pearson_r: 'Pearson r', spearman_rho: 'Spearman ρ', silhouette: 'Segment separation',
    segments: 'Segments', rows_clustered: 'Rows clustered', n: 'Rows used', rows: 'Rows', columns: 'Columns',
    missing_cells_pct: 'Missing cells', backtest_mape_pct: 'Forecast error (MAPE)', history_points: 'History points',
    horizon: 'Periods forecast', highest_mean: 'Highest group mean', lowest_mean: 'Lowest group mean',
    themes: 'Themes found', responses: 'Responses read', predictors: 'Predictors', forecast_total: 'Forecast total',
};
const PERCENT_SHARE = new Set(['accuracy', 'positive_rate', 'r_squared', 'adj_r_squared']);
const PERCENT_VALUE = new Set(['missing_cells_pct', 'backtest_mape_pct']);
const HIDDEN = new Set(['statistic', 'chi2', 'dof']);
const ORDER = ['p_value', 'f_p_value', 'r_squared', 'accuracy', 'cohens_d', 'rank_biserial', 'eta_squared',
    'epsilon_squared', 'cramers_v', 'r', 'backtest_mape_pct', 'silhouette', 'segments', 'themes', 'n', 'rows'];

export function humanize(key) {
    if (LABELS[key]) return LABELS[key];
    const text = key.replaceAll('_', ' ');
    return text.charAt(0).toUpperCase() + text.slice(1);
}

export function formatNumber(value) {
    if (value === null || value === undefined || value === '') return '–';
    if (typeof value === 'boolean') return value ? 'Yes' : 'No';
    if (typeof value !== 'number') return String(value);
    if (!Number.isFinite(value)) return String(value);
    if (Number.isInteger(value)) return value.toLocaleString();
    const abs = Math.abs(value);
    if (abs !== 0 && abs < 0.001) return value.toExponential(2);
    return value.toLocaleString(undefined, { maximumFractionDigits: abs < 1 ? 3 : 2 });
}

export function formatMetric(key, value) {
    if (typeof value !== 'number') return formatNumber(value);
    if (key.endsWith('p_value')) return value < 0.001 ? '< 0.001' : value.toFixed(3);
    if (PERCENT_SHARE.has(key)) return `${(value * 100).toFixed(1)}%`;
    if (PERCENT_VALUE.has(key)) return `${formatNumber(value)}%`;
    return formatNumber(value);
}

// A plain-words reading of a metric, from fixed statistical conventions (not from the LLM).
export function readMetric(key, value) {
    if (typeof value !== 'number') return null;
    if (key.endsWith('p_value')) return value < 0.05 ? 'Statistically significant' : 'Not significant (could be chance)';
    const abs = Math.abs(value);
    if (key === 'cohens_d') return abs < 0.2 ? 'Negligible effect' : abs < 0.5 ? 'Small effect' : abs < 0.8 ? 'Medium effect' : 'Large effect';
    if (['r', 'pearson_r', 'spearman_rho', 'rank_biserial', 'cramers_v'].includes(key)) {
        return abs < 0.1 ? 'Negligible' : abs < 0.3 ? 'Weak' : abs < 0.5 ? 'Moderate' : 'Strong';
    }
    if (['eta_squared', 'epsilon_squared'].includes(key)) return abs < 0.01 ? 'Negligible effect' : abs < 0.06 ? 'Small effect' : abs < 0.14 ? 'Medium effect' : 'Large effect';
    if (key === 'r_squared') return `Explains ${(value * 100).toFixed(0)}% of the variation`;
    if (key === 'silhouette') return value > 0.5 ? 'Clearly separated' : value > 0.25 ? 'Reasonably separated' : 'Overlapping segments';
    if (key === 'backtest_mape_pct') return value < 10 ? 'Accurate on past data' : value < 25 ? 'Fair accuracy' : 'Low accuracy';
    return null;
}

export function pickMetrics(metrics, limit = 6) {
    const entries = Object.entries(metrics ?? {})
        .filter(([key, value]) => !HIDDEN.has(key) && (typeof value === 'number' || typeof value === 'string' || typeof value === 'boolean'));
    const rank = (key) => { const i = ORDER.indexOf(key); return i === -1 ? ORDER.length : i; };
    return entries.sort(([a], [b]) => rank(a) - rank(b)).slice(0, limit);
}

// Heuristic: verdict, grounding and failed checks -> high / medium / low.
export function confidence({ verdict, grounded, failedChecks }) {
    let score = 3;
    if (verdict === 'caveats') score -= 1;
    if (verdict === 'not_suitable') score -= 1;
    if (!grounded) score -= 1;
    if (failedChecks > 0) score -= 1;
    if (score >= 3) return { level: 'high', label: 'High confidence' };
    if (score === 2) return { level: 'medium', label: 'Medium confidence' };
    return { level: 'low', label: 'Low confidence' };
}

export function methodName(method) {
    return (method ?? '').replaceAll('_', ' ').replace(/^\w/, (c) => c.toUpperCase());
}
