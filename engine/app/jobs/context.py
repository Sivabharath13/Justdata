import threading
from dataclasses import dataclass, field

from sqlalchemy import Engine

from app.jobs import queue
from app.jobs.queue import ClaimedJob
from app.jobs.types import LeaseLost


@dataclass
class JobContext:
    """What a handler may touch: its job and a fenced progress reporter."""

    engine: Engine
    job: ClaimedJob
    worker_id: str
    lease_lost: threading.Event = field(default_factory=threading.Event)
    # Set by handlers that call queue.complete() themselves to save results atomically.
    completed: bool = False

    def report(self, progress: int, step: str) -> None:
        """Fenced progress write; raises LeaseLost if the job was reaped or cancelled."""
        if self.lease_lost.is_set():
            raise LeaseLost
        written = queue.update_progress(
            self.engine, self.job.id, self.worker_id, max(0, min(progress, 100)), step
        )
        if not written:
            self.lease_lost.set()
            raise LeaseLost
