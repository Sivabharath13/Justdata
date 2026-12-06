"""Payload models per (job type, version). Payloads are written once by PHP as {"v": 1, ...}."""

import json
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, ValidationError, model_validator

from app.jobs.types import ErrorCode, JobFailed, JobType


class Payload(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)


class NoopPayloadV1(Payload):
    """Bounds match web/app/Http/Requests/Dev/StartNoopJobRequest.php."""

    v: Literal[1]
    steps: int = Field(ge=1, le=20)
    step_ms: int = Field(ge=0, le=5000)
    fail_at_step: int | None = Field(default=None, ge=1)

    @model_validator(mode="after")
    def fail_step_within_steps(self) -> "NoopPayloadV1":
        if self.fail_at_step is not None and self.fail_at_step > self.steps:
            raise ValueError("fail_at_step must not exceed steps")
        return self


class IngestPayloadV1(Payload):
    v: Literal[1]


class AnalyzeOptions(Payload):
    require_approval: bool = False
    language: str = Field(default="en", max_length=10)


class AnalyzePayloadV1(Payload):
    v: Literal[1]
    options: AnalyzeOptions = AnalyzeOptions()


class QualityPayloadV1(Payload):
    v: Literal[1]


# Export (M17) is added when its slice lands.
PAYLOAD_MODELS: dict[tuple[str, int], type[Payload]] = {
    (JobType.NOOP, 1): NoopPayloadV1,
    (JobType.INGEST, 1): IngestPayloadV1,
    (JobType.ANALYZE, 1): AnalyzePayloadV1,
    (JobType.QUALITY, 1): QualityPayloadV1,
}


def parse_payload(job_type: str, raw: str | bytes | dict[str, Any] | None) -> Payload:
    try:
        data = json.loads(raw) if isinstance(raw, str | bytes) else raw
    except json.JSONDecodeError as error:
        raise JobFailed(ErrorCode.INVALID_PAYLOAD) from error

    if not isinstance(data, dict):
        raise JobFailed(ErrorCode.INVALID_PAYLOAD)

    model = PAYLOAD_MODELS.get((job_type, data.get("v")))
    if model is None:
        raise JobFailed(ErrorCode.INVALID_PAYLOAD)

    try:
        return model.model_validate(data)
    except ValidationError as error:
        raise JobFailed(ErrorCode.INVALID_PAYLOAD) from error
