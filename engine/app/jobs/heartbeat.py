import logging
import threading

from sqlalchemy import Engine
from sqlalchemy.exc import SQLAlchemyError

from app.jobs import queue

log = logging.getLogger(__name__)


class Heartbeat(threading.Thread):
    """Refreshes the job lease (locked_at) every `interval` seconds on its own connection.

    Sets `lease_lost` if the fenced refresh hits no row (job reaped or cancelled).
    A DB error is logged and retried next tick; if it persists the reaper takes the job back.
    """

    def __init__(
        self,
        engine: Engine,
        job_id: int,
        worker_id: str,
        interval: float,
        lease_lost: threading.Event,
    ) -> None:
        super().__init__(name=f"heartbeat-{job_id}", daemon=True)
        self._engine = engine
        self._job_id = job_id
        self._worker_id = worker_id
        self._interval = interval
        self._stopped = threading.Event()
        self.lease_lost = lease_lost

    def run(self) -> None:
        while not self._stopped.wait(self._interval):
            if not self.beat():
                return

    def beat(self) -> bool:
        """One refresh. Returns False once the lease is known to be lost."""
        try:
            if queue.heartbeat(self._engine, self._job_id, self._worker_id):
                return True
        except SQLAlchemyError:
            log.warning("heartbeat failed for job %s; will retry", self._job_id, exc_info=True)
            return True
        log.warning("lease lost for job %s", self._job_id)
        self.lease_lost.set()
        return False

    def stop(self) -> None:
        self._stopped.set()
        if self.is_alive():
            self.join(timeout=self._interval)
