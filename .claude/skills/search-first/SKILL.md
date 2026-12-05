---
name: search-first
description: Use before writing any new utility, parser, statistical method, chart helper or integration. Checks whether existing code or a well-known library already does it.
---
# Search first

1. Search this repo: grep for similar names and keywords. Check docs/code-structure.md for the owning module.
2. Check installed packages: web/composer.json, engine/requirements.txt.
3. Check well-known libraries for the job:
   - File parsing: pandas read_csv/read_excel, openpyxl, charset-normalizer
   - Statistics: scipy.stats, statsmodels, pingouin
   - ML: scikit-learn. Forecasting: statsmodels ExponentialSmoothing, statsforecast
   - Text/themes: scikit-learn TF-IDF, sentence-transformers, BERTopic
   - PHP: Laravel validation, queues, storage, policies; PhpSpreadsheet; dompdf
   - JS: Apache ECharts (charts), Tabulator (tables)
4. Decide in this order: reuse repo code > installed package > well-known package > new code.
5. Write the decision in one line in the plan, e.g. "search-first: scipy.stats.mannwhitneyu, no new code".

Write new code only when nothing fits, and say why.
