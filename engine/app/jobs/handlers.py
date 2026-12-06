from collections.abc import Callable
from typing import Any

from app.config import Settings
from app.jobs.analyze import run_analyze
from app.jobs.context import JobContext
from app.jobs.ingest import run_ingest
from app.jobs.noop import run_noop
from app.jobs.quality import run_quality
from app.jobs.types import JobType

Handler = Callable[[JobContext, Any], None]


def build_handlers(settings: Settings) -> dict[str, Handler]:
    """Registry type -> handler. noop is registered only in local/testing (ADR 001 §10)."""
    handlers: dict[str, Handler] = {
        JobType.INGEST: run_ingest,
        JobType.ANALYZE: run_analyze,
        JobType.QUALITY: run_quality,
    }
    if settings.is_dev:
        handlers[JobType.NOOP] = run_noop
    return handlers
