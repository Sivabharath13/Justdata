# PHP <-> Python contract

Status: draft from the build guide (Appendix B). The architect finalises it in M03 (ADR 001).

## Transport
MySQL is the only channel. Laravel inserts a row in `analysis_jobs` (status `queued`).
The Python worker claims it with `SELECT ... FOR UPDATE SKIP LOCKED` (MariaDB 10.6+ / MySQL 8),
sets `locked_by`, `locked_at`, `status=running`, and updates `progress` / `current_step` as it goes.
The web polls `GET /api/jobs/{id}` for status.

## Job payload (analysis_jobs.payload)
```json
{
  "job_id": 812,
  "type": "analyze",
  "dataset_id": 45,
  "question": "Does discount increase sales? Use linear regression",
  "options": { "require_approval": true, "language": "en" }
}
```

## Standard method result (every app/methods/* function)
```json
{
  "method": "linear_regression",
  "tables":  [{ "title": "Coefficients", "columns": ["term","coef","p_value","ci_low","ci_high"], "rows": [] }],
  "charts":  [{ "type": "scatter", "title": "Discount vs sales", "x": "discount", "y": "sales", "data_ref": "t0" }],
  "metrics": { "r2": 0.41, "n": 1240 },
  "assumptions": [{ "check": "normal_residuals", "passed": false, "detail": "skewed; log(sales) used" }],
  "warnings": ["Association, not proof of cause"],
  "code": "statsmodels.OLS(np.log(sales), X).fit()"
}
```

## Validator verdict
```json
{
  "user_method": "linear_regression",
  "verdict": "caveats",
  "reason": "Target is numeric and n=1240 is enough, but residuals are skewed.",
  "chosen_method": "linear_regression_log_target",
  "alternative": "spearman_correlation"
}
```

## Method selection matrix
| Question goal | Data needed | Technique |
|---|---|---|
| What is happening? | Any | EDA + descriptive (always runs first) |
| Is A different from B? / Did the change work? | Numeric + group column | Hypothesis test (t-test, Welch, Mann-Whitney, chi-square, ANOVA) |
| Did version A beat B? (randomised) | Experiment data | A/B test with sample-size check |
| What drives Y? How does X affect Y? | Numeric target | Linear regression |
| Same, yes/no outcome | Binary target | Logistic regression |
| Predict next months | Date + numeric | Time-series forecast |
| What are customers saying? | Text column | Thematic analysis |
| Group my customers | Several numeric columns | Clustering (K-means) |
