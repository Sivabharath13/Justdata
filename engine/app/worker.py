"""Job worker: python -m app.worker  (ADR 001).

Loop: reap expired leases -> claim one job -> run it -> back off when idle.
First SIGINT/SIGTERM: finish the current job, then exit. Second: exit now (the reaper
requeues the unfinished job after the lease expires).
"""

import logging
import os
import random
import secrets
import signal
import socket
import threading
from types import FrameType

from sqlalchemy import Engine
from sqlalchemy.exc import SQLAlchemyError

from app.config import Settings, get_settings
from app.db import make_engine
from app.jobs import queue
from app.jobs.context import JobContext
from app.jobs.handlers import Handler, build_handlers
from app.jobs.heartbeat import Heartbeat
from app.jobs.payloads import parse_payload
from app.jobs.queue import ClaimedJob
from app.jobs.types import USER_MESSAGES, ErrorCode, JobFailed, LeaseLost

log = logging.getLogger("app.worker")


def make_worker_id() -> str:
    host = socket.gethostname()[:40]
    return f"{host}:{os.getpid()}:{secrets.token_hex(4)}"


def idle_delay(idle_rounds: int, settings: Settings, rng: random.Random) -> float:
    """Seconds to sleep: min_ms doubling per idle round up to max_ms, with +/-20% jitter."""
    base_ms = min(settings.job_poll_min_ms * 2 ** min(idle_rounds, 16), settings.job_poll_max_ms)
    return base_ms * rng.uniform(0.8, 1.2) / 1000


def process(
    engine: Engine,
    settings: Settings,
    worker_id: str,
    handlers: dict[str, Handler],
    job: ClaimedJob,
) -> None:
    context = JobContext(engine=engine, job=job, worker_id=worker_id)
    heartbeat = Heartbeat(
        engine, job.id, worker_id, settings.job_heartbeat_seconds, context.lease_lost
    )
    heartbeat.start()
    try:
        handler = handlers.get(job.type)
        if handler is None:
            raise JobFailed(ErrorCode.UNKNOWN_TYPE)
        handler(context, parse_payload(job.type, job.payload))
        if context.completed or (
            not context.lease_lost.is_set() and queue.complete(engine, job.id, worker_id)
        ):
            log.info("job %s done", job.id)
        else:
            log.warning("job %s finished but lease was lost; result discarded", job.id)
    except JobFailed as failure:
        log.info("job %s failed: %s", job.id, failure.code)
        queue.fail(engine, job.id, worker_id, failure.code, failure.message)
    except LeaseLost:
        log.warning("job %s stopped: lease lost (reaped or cancelled)", job.id)
    except Exception:
        # Traceback goes to the log only; the user sees a fixed message with the job id.
        log.exception("job %s crashed", job.id)
        message = f"{USER_MESSAGES[ErrorCode.INTERNAL]} (job #{job.id})"
        queue.fail(engine, job.id, worker_id, ErrorCode.INTERNAL, message)
    finally:
        heartbeat.stop()


def run_once(
    engine: Engine, settings: Settings, worker_id: str, handlers: dict[str, Handler]
) -> bool:
    """Reap, then claim and run at most one job. Returns True if a job was processed."""
    reaped = queue.reap(engine, settings.job_lease_seconds, settings.job_max_attempts)
    if reaped:
        log.warning("reaped %s job(s) with expired leases", reaped)
    job = queue.claim(engine, worker_id)
    if job is None:
        return False
    log.info("job %s claimed (type=%s, attempt %s)", job.id, job.type, job.attempts)
    process(engine, settings, worker_id, handlers, job)
    return True


def run_forever(settings: Settings, stop: threading.Event) -> None:
    engine = make_engine(settings)
    worker_id = make_worker_id()
    handlers = build_handlers(settings)
    rng = random.Random()  # noqa: S311 - jitter, not security
    idle_rounds = 0
    log.info("worker %s started (env=%s, types=%s)", worker_id, settings.app_env, list(handlers))
    while not stop.is_set():
        try:
            if run_once(engine, settings, worker_id, handlers):
                idle_rounds = 0
                continue
        except SQLAlchemyError:
            # DB down or restarting: keep the worker alive and back off; leases protect jobs.
            log.exception("database error in worker loop")
        stop.wait(idle_delay(idle_rounds, settings, rng))
        idle_rounds += 1
    log.info("worker %s stopped", worker_id)


def install_signal_handlers(stop: threading.Event) -> None:
    def handle(signum: int, _frame: FrameType | None) -> None:
        if stop.is_set():
            raise SystemExit(1)
        log.info("signal %s: finishing current job, then exiting (send again to force)", signum)
        stop.set()

    signal.signal(signal.SIGINT, handle)
    signal.signal(signal.SIGTERM, handle)


def main() -> None:
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s %(message)s")
    stop = threading.Event()
    install_signal_handlers(stop)
    run_forever(get_settings(), stop)


if __name__ == "__main__":
    main()
