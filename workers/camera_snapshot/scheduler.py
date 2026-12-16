"""زمان‌بندی مستقل و دائمی بررسی Snapshot دوربین‌ها."""

import logging
import threading
import time

from infrastructure.logging.setup import setup_logging
from workers.camera_snapshot.worker import (
    CameraSnapshotWorker,
    interval_seconds,
)


class CameraSnapshotScheduler:
    def __init__(self, worker=None, interval=None):
        setup_logging()
        self.logger = logging.getLogger(
            "fleet_monitoring.camera_snapshot.scheduler"
        )
        self.worker = worker or CameraSnapshotWorker()

        if interval is None:
            interval = self.worker.camera.get("snapshot_interval")

        self.interval = interval_seconds(interval)

    def run_forever(self, stop_event=None):
        stop_event = stop_event or threading.Event()

        self.logger.info(
            "Camera snapshot scheduler started; interval=%d seconds",
            self.interval,
        )

        while not stop_event.is_set():
            cycle_started_at = time.monotonic()

            try:
                self.worker.run_once()
            except Exception:
                self.logger.exception(
                    "Camera snapshot cycle failed; retrying next cycle."
                )

            elapsed = time.monotonic() - cycle_started_at
            remaining = max(0.0, self.interval - elapsed)

            if stop_event.wait(remaining):
                break

        self.logger.info("Camera snapshot scheduler stopped.")
