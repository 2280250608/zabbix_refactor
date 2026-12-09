"""
مسئولیت: آزمون مسیر فقط‌خواندنی HealthRunner.
وظایف: بررسی ارزیابی، قفل و عدم فراخوانی Sender.
وابستگی‌ها: unittest و HealthRunner.
محدودیت: Repository، Service و Sender ساختگی هستند.
"""

import os
import tempfile
import unittest

from application.health.runner import HealthRunner


class FakeRepository:
    def get_host_by_name(self, vehicle_id):
        return {
            "hostid": "10648",
            "host": str(vehicle_id),
            "name": "Vehicle " + str(vehicle_id),
        }


class FakeService:
    def evaluate_vehicle(self, host_id):
        return {
            "status": "healthy",
            "problems": [],
            "unknowns": [],
        }


class FakeSender:
    def __init__(self):
        self.calls = 0

    def send_vehicle_health(self, host_name, result):
        self.calls += 1
        raise AssertionError("Sender must not be called in read-only mode")


class HealthRunnerReadOnlyTests(unittest.TestCase):
    def test_evaluates_without_sender(self):
        with tempfile.TemporaryDirectory() as lock_dir:
            sender = FakeSender()
            runner = HealthRunner(
                service=FakeService(),
                repository=FakeRepository(),
                sender=sender,
                lock_dir=lock_dir,
            )

            result = runner.evaluate_vehicle_read_only("1050")

            self.assertFalse(result["busy"])
            self.assertEqual(result["vehicle_id"], "1050")
            self.assertEqual(result["host_id"], "10648")
            self.assertEqual(result["result"]["status"], "healthy")
            self.assertFalse(result["sent"])
            self.assertEqual(sender.calls, 0)
            self.assertTrue(
                os.path.exists(
                    os.path.join(lock_dir, "vehicle_1050.lock")
                )
            )

    def test_rejects_non_numeric_vehicle_id(self):
        with tempfile.TemporaryDirectory() as lock_dir:
            runner = HealthRunner(
                service=FakeService(),
                repository=FakeRepository(),
                sender=FakeSender(),
                lock_dir=lock_dir,
            )

            with self.assertRaises(ValueError):
                runner.evaluate_vehicle_read_only("vehicle-1050")


if __name__ == "__main__":
    unittest.main()
