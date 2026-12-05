import random

import pytest

from app.config import Settings
from app.jobs.handlers import build_handlers
from app.jobs.payloads import NoopPayloadV1, parse_payload
from app.jobs.types import ErrorCode, JobFailed
from app.worker import idle_delay, make_worker_id


def test_valid_noop_payload_from_json_string() -> None:
    payload = parse_payload("noop", '{"v": 1, "steps": 3, "step_ms": 10, "fail_at_step": 2}')

    assert payload == NoopPayloadV1(v=1, steps=3, step_ms=10, fail_at_step=2)


@pytest.mark.parametrize(
    ("job_type", "raw"),
    [
        ("noop", '{"v": 2, "steps": 3, "step_ms": 0}'),  # unknown version
        ("noop", '{"steps": 3, "step_ms": 0}'),  # no version
        ("ingest", '{"v": 1}'),  # type has no payload model yet
        ("noop", '{"v": 1, "steps": 0, "step_ms": 0}'),  # below bounds
        ("noop", '{"v": 1, "steps": 21, "step_ms": 0}'),  # above bounds
        ("noop", '{"v": 1, "steps": 2, "step_ms": 5001}'),
        ("noop", '{"v": 1, "steps": 2, "step_ms": 0, "fail_at_step": 3}'),  # after last step
        ("noop", '{"v": 1, "steps": 2, "step_ms": 0, "extra": true}'),  # extra=forbid
        ("noop", "not json"),
        ("noop", "[1, 2]"),
        ("noop", None),
    ],
)
def test_invalid_payloads_fail_with_invalid_payload(job_type: str, raw: str | None) -> None:
    with pytest.raises(JobFailed) as failure:
        parse_payload(job_type, raw)

    assert failure.value.code == ErrorCode.INVALID_PAYLOAD


@pytest.mark.parametrize(
    ("env", "has_noop"), [("local", True), ("testing", True), ("production", False)]
)
def test_noop_handler_exists_only_in_dev(env: str, has_noop: bool) -> None:
    assert ("noop" in build_handlers(Settings(app_env=env))) is has_noop


def test_app_env_defaults_to_production() -> None:
    assert Settings.model_fields["app_env"].default == "production"


def test_job_failed_messages_are_capped() -> None:
    assert len(JobFailed(ErrorCode.INTERNAL, "x" * 900).message) == 500


@pytest.mark.parametrize("idle_rounds", [0, 1, 3, 10, 1000])
def test_idle_delay_stays_within_bounds(idle_rounds: int) -> None:
    settings = Settings()
    delay = idle_delay(idle_rounds, settings, random.Random(idle_rounds))

    assert settings.job_poll_min_ms * 0.8 / 1000 <= delay <= settings.job_poll_max_ms * 1.2 / 1000


def test_idle_delay_doubles_then_caps() -> None:
    no_jitter = random.Random()
    no_jitter.uniform = lambda _a, _b: 1.0  # type: ignore[method-assign]
    settings = Settings()

    delays = [idle_delay(rounds, settings, no_jitter) for rounds in range(6)]

    assert delays == [0.5, 1.0, 2.0, 4.0, 5.0, 5.0]


def test_worker_id_fits_the_column() -> None:
    assert len(make_worker_id()) <= 60
