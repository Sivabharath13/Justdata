"""SQL for datasets and analysis outputs. Static statements with bound params only."""

import json
from dataclasses import dataclass, field
from typing import Any

from sqlalchemy import Connection, Engine, text

from app.jsonable import to_jsonable
from app.profile.profiler import DatasetProfile


@dataclass(frozen=True)
class DatasetRow:
    id: int
    user_id: int
    name: str
    source_type: str
    file_path: str | None
    status: str
    sheet_name: str | None = None


@dataclass(frozen=True)
class ColumnMeta:
    name: str
    original_name: str
    dtype: str
    semantic_type: str | None
    n_unique: int
    missing_pct: float


@dataclass(frozen=True)
class AppliedStep:
    """One user-approved data quality fix: the chosen option of an applied recommendation."""

    action: str
    column: str | None
    params: dict[str, Any] = field(default_factory=dict)


def _json(value: Any) -> str:
    return json.dumps(to_jsonable(value), ensure_ascii=False)


def get_dataset(engine: Engine, dataset_id: int) -> DatasetRow | None:
    sql = text(
        "SELECT id, user_id, name, source_type, file_path, status, sheet_name FROM datasets"
        " WHERE id = :id"
    )
    with engine.connect() as connection:
        row = connection.execute(sql, {"id": dataset_id}).mappings().first()
    return DatasetRow(**row) if row else None


def set_dataset_status(
    engine: Engine, dataset_id: int, status: str, error: str | None = None
) -> None:
    sql = text(
        "UPDATE datasets SET status = :status, error = :error, updated_at = NOW() WHERE id = :id"
    )
    with engine.begin() as connection:
        connection.execute(sql, {"id": dataset_id, "status": status, "error": error})


def save_profile(connection: Connection, dataset_id: int, table: str, rows: int,
                 sheet: str | None, profile: DatasetProfile) -> None:  # fmt: skip
    connection.execute(
        text("DELETE FROM dataset_columns WHERE dataset_id = :id"), {"id": dataset_id}
    )
    insert = text(
        "INSERT INTO dataset_columns (dataset_id, position, name, original_name, dtype, semantic_type,"
        " missing_pct, n_unique, stats, issues, created_at, updated_at) VALUES (:dataset_id, :position,"
        " :name, :original_name, :dtype, :semantic_type, :missing_pct, :n_unique, :stats, :issues,"
        " NOW(), NOW())"
    )
    for column in profile.columns:
        connection.execute(insert, {
            "dataset_id": dataset_id, "position": column.position, "name": column.name,
            "original_name": column.original_name[:190], "dtype": column.dtype,
            "semantic_type": column.semantic_type, "missing_pct": column.missing_pct,
            "n_unique": column.n_unique, "stats": _json(column.stats), "issues": _json(column.issues),
        })  # fmt: skip
    connection.execute(
        text(
            "UPDATE datasets SET status = 'ready', table_name = :table, row_count = :rows,"
            " col_count = :cols, sheet_name = :sheet, health_score = :score, health_issues = :issues,"
            " error = NULL, updated_at = NOW() WHERE id = :id"
        ),
        {
            "id": dataset_id, "table": table, "rows": rows, "cols": len(profile.columns),
            "sheet": sheet, "score": profile.health_score, "issues": _json(profile.top_issues),
        },
    )  # fmt: skip


def get_columns(engine: Engine, dataset_id: int) -> list[ColumnMeta]:
    sql = text(
        "SELECT name, original_name, dtype, semantic_type, n_unique, missing_pct FROM dataset_columns"
        " WHERE dataset_id = :id ORDER BY position"
    )
    with engine.connect() as connection:
        rows = connection.execute(sql, {"id": dataset_id}).mappings().all()
    return [ColumnMeta(**{**row, "missing_pct": float(row["missing_pct"])}) for row in rows]


def save_analysis(connection: Connection, job_id: int, output: dict[str, Any]) -> None:
    """Persist plan, cleaning log, result, charts and report for one job (same txn as `done`)."""
    plan = output["plan"]
    connection.execute(
        text(
            "INSERT INTO analysis_plans (job_id, goal, target_column, params, user_method, chosen_method,"
            " verdict, reason, steps, approved_at, created_at, updated_at) VALUES (:job, :goal, :target,"
            " :params, :user_method, :method, :verdict, :reason, :steps, NOW(), NOW(), NOW())"
        ),
        {
            "job": job_id, "goal": plan["goal"], "target": plan.get("target_column"),
            "params": _json(plan.get("params", {})), "user_method": plan.get("user_method"),
            "method": plan["chosen_method"], "verdict": plan["verdict"], "reason": plan["reason"],
            "steps": _json(plan["steps"]),
        },
    )  # fmt: skip
    insert_log = text(
        "INSERT INTO cleaning_logs (job_id, step_no, action, column_name, rows_affected, detail,"
        " created_at, updated_at) VALUES (:job, :step, :action, :column, :rows, :detail, NOW(), NOW())"
    )
    for number, entry in enumerate(output["cleaning"], start=1):
        connection.execute(insert_log, {
            "job": job_id, "step": number, "action": entry["action"], "column": entry.get("column"),
            "rows": entry.get("rows_affected", 0), "detail": entry.get("detail"),
        })  # fmt: skip
    result = output["result"]
    connection.execute(
        text(
            "INSERT INTO analysis_results (job_id, method, tables, metrics, assumptions, warnings, code,"
            " created_at, updated_at) VALUES (:job, :method, :tables, :metrics, :assumptions, :warnings,"
            " :code, NOW(), NOW())"
        ),
        {
            "job": job_id, "method": result["method"], "tables": _json(result["tables"]),
            "metrics": _json(result["metrics"]), "assumptions": _json(result["assumptions"]),
            "warnings": _json(result["warnings"]), "code": result.get("code"),
        },
    )  # fmt: skip
    insert_chart = text(
        "INSERT INTO charts (job_id, chart_type, title, spec, position, created_at, updated_at)"
        " VALUES (:job, :type, :title, :spec, :position, NOW(), NOW())"
    )
    for position, chart in enumerate(output["charts"]):
        connection.execute(insert_chart, {
            "job": job_id, "type": chart["type"], "title": chart["title"][:190],
            "spec": _json(chart["spec"]), "position": position,
        })  # fmt: skip
    report = output["report"]
    connection.execute(
        text(
            "INSERT INTO reports (job_id, summary, body, caveats, follow_ups, grounding_passed,"
            " answered_by, created_at, updated_at) VALUES (:job, :summary, :body, :caveats, :follow_ups,"
            " :grounded, :answered_by, NOW(), NOW())"
        ),
        {
            "job": job_id, "summary": report["summary"], "body": _json(report["body"]),
            "caveats": _json(report["caveats"]), "follow_ups": _json(report["follow_ups"]),
            "grounded": report["grounding_passed"],
            "answered_by": report.get("answered_by"),
        },
    )  # fmt: skip


def get_past_analyses(
    engine: Engine, dataset_id: int, user_id: int, exclude_job: int, limit: int = 5
) -> list[dict[str, Any]]:
    """Memory for the LLM: earlier finished questions on this dataset by the same user."""
    query = text(
        "SELECT j.question, p.chosen_method, r.summary FROM analysis_jobs j"
        " JOIN analysis_plans p ON p.job_id = j.id JOIN reports r ON r.job_id = j.id"
        " WHERE j.dataset_id = :dataset AND j.user_id = :user AND j.id <> :job AND j.status = 'done'"
        " ORDER BY j.id DESC LIMIT :limit"
    )
    params = {"dataset": dataset_id, "user": user_id, "job": exclude_job, "limit": limit}
    with engine.connect() as connection:
        rows = connection.execute(query, params).mappings().all()
    return [
        {"question": r["question"], "method": r["chosen_method"], "summary": r["summary"]}
        for r in rows
    ]


def get_applied_steps(engine: Engine, dataset_id: int) -> list[AppliedStep]:
    """Approved fixes for one dataset. A chosen option that is not in the stored list replays as
    an unknown action, so the replay skips and logs it instead of guessing."""
    sql = text(
        "SELECT column_name, options, chosen_option FROM data_quality_recommendations"
        " WHERE dataset_id = :id AND status = 'applied' ORDER BY id"
    )
    with engine.connect() as connection:
        rows = connection.execute(sql, {"id": dataset_id}).mappings().all()
    steps = []
    for row in rows:
        options = json.loads(row["options"] or "[]")
        chosen = next((o for o in options if o.get("key") == row["chosen_option"]), None)
        steps.append(
            AppliedStep(chosen["action"], row["column_name"], chosen.get("params") or {})
            if chosen
            else AppliedStep("unknown", row["column_name"])
        )
    return steps


def save_recommendations(
    connection: Connection, dataset_id: int, recommendations: list[dict[str, Any]]
) -> None:
    """Replace pending recommendations; keep the user's applied/dismissed decisions (only their
    evidence and wording are refreshed, never their options)."""
    decided = set(
        connection.execute(
            text(
                "SELECT check_key FROM data_quality_recommendations"
                " WHERE dataset_id = :id AND status <> 'pending'"
            ),
            {"id": dataset_id},
        ).scalars()
    )
    connection.execute(
        text(
            "DELETE FROM data_quality_recommendations WHERE dataset_id = :id AND status = 'pending'"
        ),
        {"id": dataset_id},
    )
    refresh = text(
        "UPDATE data_quality_recommendations SET severity = :severity, title = :title,"
        " explanation = :explanation, evidence = :evidence, worded_by = :worded_by,"
        " updated_at = NOW() WHERE dataset_id = :dataset_id AND check_key = :check_key"
    )
    insert = text(
        "INSERT INTO data_quality_recommendations (dataset_id, check_key, issue_type, column_name,"
        " severity, title, explanation, evidence, options, suggested_option, worded_by, status,"
        " created_at, updated_at) VALUES (:dataset_id, :check_key, :issue_type, :column_name,"
        " :severity, :title, :explanation, :evidence, :options, :suggested_option, :worded_by,"
        " 'pending', NOW(), NOW())"
    )
    for rec in recommendations:
        values = {
            "dataset_id": dataset_id, "check_key": rec["check_key"][:220],
            "issue_type": rec["issue_type"], "column_name": rec["column"],
            "severity": rec["severity"], "title": rec["title"][:190],
            "explanation": rec["explanation"], "evidence": _json(rec["evidence"]),
            "options": _json(rec["options"]), "suggested_option": rec["suggested"],
            "worded_by": rec["worded_by"],
        }  # fmt: skip
        connection.execute(refresh if values["check_key"] in decided else insert, values)
