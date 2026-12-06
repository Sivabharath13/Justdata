from enum import StrEnum


class JobType(StrEnum):
    """Mirrors web/app/Enums/JobType.php."""

    INGEST = "ingest"
    ANALYZE = "analyze"
    EXPORT = "export"
    QUALITY = "quality"  # M24: re-check data quality recommendations
    NOOP = "noop"  # local/testing only


class JobStatus(StrEnum):
    """Mirrors web/app/Enums/JobStatus.php."""

    QUEUED = "queued"
    RUNNING = "running"
    AWAITING_APPROVAL = "awaiting_approval"
    DONE = "done"
    FAILED = "failed"
    CANCELLED = "cancelled"


class ErrorCode(StrEnum):
    UNKNOWN_TYPE = "unknown_type"
    INVALID_PAYLOAD = "invalid_payload"
    DATASET_NOT_FOUND = "dataset_not_found"
    INGEST_FAILED = "ingest_failed"
    ANALYSIS_FAILED = "analysis_failed"
    LEASE_EXPIRED = "lease_expired"
    INTERNAL = "internal"


# Shown to users as-is, so never include data values, paths or exception text.
USER_MESSAGES: dict[ErrorCode, str] = {
    ErrorCode.UNKNOWN_TYPE: "This kind of job is not supported.",
    ErrorCode.INVALID_PAYLOAD: "The job request was not valid.",
    ErrorCode.DATASET_NOT_FOUND: "The dataset for this job no longer exists.",
    ErrorCode.INGEST_FAILED: "We could not read this file.",
    ErrorCode.ANALYSIS_FAILED: "The analysis could not be completed.",
    ErrorCode.LEASE_EXPIRED: "The analysis engine stopped responding. Please try again.",
    ErrorCode.INTERNAL: "Something went wrong on our side.",
}

MAX_ERROR_LENGTH = 500


class JobFailed(Exception):
    """A handled failure: the job fails at once with a user-safe message (no retry)."""

    def __init__(self, code: ErrorCode, message: str | None = None) -> None:
        self.code = code
        self.message = (message or USER_MESSAGES[code])[:MAX_ERROR_LENGTH]
        super().__init__(self.message)


class LeaseLost(Exception):
    """The job was reaped or cancelled while running; stop without writing results."""
