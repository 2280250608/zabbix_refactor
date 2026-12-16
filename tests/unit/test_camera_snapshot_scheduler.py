"""آزمون زمان‌بندی چرخه‌های Camera Snapshot."""

import unittest
from unittest.mock import Mock, patch

from workers.camera_snapshot.scheduler import CameraSnapshotScheduler


class FakeStopEvent:
    def __init__(self):
        self.wait_timeout = None

    def is_set(self):
        return False

    def wait(self, timeout):
        self.wait_timeout = timeout
        return True


class CameraSnapshotSchedulerTests(unittest.TestCase):

    def make_scheduler(self):
        worker = Mock()
        scheduler = CameraSnapshotScheduler(
            worker=worker,
            interval="5m",
        )
        return scheduler, worker

    def test_waits_only_for_remaining_interval(self):
        scheduler, worker = self.make_scheduler()
        stop_event = FakeStopEvent()

        with patch(
            "workers.camera_snapshot.scheduler.time.monotonic",
            side_effect=[100.0, 170.0],
        ):
            scheduler.run_forever(stop_event)

        worker.run_once.assert_called_once()
        self.assertEqual(stop_event.wait_timeout, 230.0)

    def test_does_not_wait_after_cycle_exceeds_interval(self):
        scheduler, worker = self.make_scheduler()
        stop_event = FakeStopEvent()

        with patch(
            "workers.camera_snapshot.scheduler.time.monotonic",
            side_effect=[100.0, 420.0],
        ):
            scheduler.run_forever(stop_event)

        worker.run_once.assert_called_once()
        self.assertEqual(stop_event.wait_timeout, 0.0)

    def test_failed_cycle_still_respects_start_interval(self):
        scheduler, worker = self.make_scheduler()
        worker.run_once.side_effect = RuntimeError("test failure")
        stop_event = FakeStopEvent()

        with patch(
            "workers.camera_snapshot.scheduler.time.monotonic",
            side_effect=[100.0, 130.0],
        ):
            scheduler.run_forever(stop_event)

        self.assertEqual(stop_event.wait_timeout, 270.0)


if __name__ == "__main__":
    unittest.main()
