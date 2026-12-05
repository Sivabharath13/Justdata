"""Demo job (local/testing only): walks through N steps so the queue and progress UI can be seen."""

import time

from app.jobs.context import JobContext
from app.jobs.payloads import NoopPayloadV1
from app.jobs.types import ErrorCode, JobFailed


def run_noop(context: JobContext, payload: NoopPayloadV1) -> None:
    for step in range(1, payload.steps + 1):
        if payload.fail_at_step == step:
            raise JobFailed(
                ErrorCode.ANALYSIS_FAILED, f"The demo job failed on purpose at step {step}."
            )
        time.sleep(payload.step_ms / 1000)
        # 100% is written only by queue.complete(), together with status=done.
        context.report(min(99, step * 100 // payload.steps), f"Step {step} of {payload.steps}")
