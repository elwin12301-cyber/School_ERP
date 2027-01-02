"""Runs background jobs. Start with: python -m erp.worker"""

import logging as std_logging
import signal
import time
from pathlib import Path
from tempfile import gettempdir
from types import FrameType

from sqlalchemy.exc import SQLAlchemyError

from erp.core import jobs, logging
from erp.core.settings import get_settings
from erp.modules.admissions import cleanup as admission_cleanup  # noqa: F401
from erp.modules.attendance import registration as attendance_registration  # noqa: F401
from erp.modules.communication import automatic, threads  # noqa: F401
from erp.modules.exams import registration as exam_registration  # noqa: F401
from erp.modules.fees import registration as fee_registration  # noqa: F401
from erp.modules.hr import leaving  # noqa: F401  registers the job handlers
from erp.modules.identity import cleanup, mail  # noqa: F401  registers the job handlers
from erp.modules.library import lending as library_jobs  # noqa: F401
from erp.modules.payments import jobs as payment_jobs  # noqa: F401
from erp.modules.students import import_jobs, registration  # noqa: F401
from erp.modules.transport import fleet as transport_fleet_jobs  # noqa: F401

log = std_logging.getLogger("erp.worker")
ALIVE = Path(gettempdir()) / "worker-alive"


def work_once() -> float:
    """Runs one job. Returns how many seconds to wait before looking again."""
    try:
        return 0 if jobs.run_next() else 1
    except SQLAlchemyError as error:
        # The database is restarting, or has not been set up yet. Jobs stay queued meanwhile.
        log.error("database unavailable: %s", type(error).__name__)
        return 5


def main() -> None:
    logging.configure(get_settings().log_level)
    running = True

    def stop(_signal: int, _frame: FrameType | None) -> None:
        nonlocal running
        running = False

    signal.signal(signal.SIGTERM, stop)
    signal.signal(signal.SIGINT, stop)
    while running:
        ALIVE.touch()
        time.sleep(work_once())


if __name__ == "__main__":
    main()
