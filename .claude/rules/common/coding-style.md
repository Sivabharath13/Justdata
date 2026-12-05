# Coding style

General
- Small functions (under ~40 lines), one job each. Clear names, no abbreviations.
- No dead code, commented-out code or unused imports.
- Follow the existing pattern in the module before inventing a new one.
- Comments explain why, not what.

PHP (Laravel)
- PSR-12, declare(strict_types=1), typed params and return types. Format with Laravel Pint.
- Thin controllers: FormRequest validates -> Service does the work -> JSON/Resource returned.
- Business logic in app/Services. DB access through Eloquent models.

Python (engine)
- Python 3.11+, type hints everywhere, ruff + black.
- Analysis methods in app/methods/ are pure: DataFrame + params in, result dict out. No DB or HTTP inside.
- Every method returns: {"tables": [], "charts": [], "metrics": {}, "assumptions": [], "warnings": []}

Frontend
- Plain HTML/CSS/JS with ES modules. One JS module per page in public/js/pages/.
- All requests go through public/js/api.js. No inline scripts.
- CSS variables for colours. Mobile-first.

MySQL (XAMPP MariaDB 10.11 locally, MySQL 8 in production)
- snake_case names. Every table has id, created_at, updated_at.
- Every schema change is a Laravel migration. Never edit the DB by hand.
- Use only SQL that works on both MariaDB 10.11 and MySQL 8 (SKIP LOCKED is fine on both).
