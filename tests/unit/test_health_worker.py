"""
مسئولیت: آزمون Worker اجرای دوره‌ای Health.
وظایف: بررسی دریافت پویای خودروها، اجرای Runner و ثبت خطای مستقل.
وابستگی‌ها: unittest و PeriodicHealthWorker.
محدودیت: هیچ ارتباط واقعی با Zabbix یا zabbix_sender برقرار نمی‌شود.
"""

import unittest

from workers.health.periodic_worker import PeriodicHealthWorker


class FakeRunner:
    def __init__(self):
        self.processed = []

    def evaluate_vehicle_read_only(self, vehicle_id):
        self.processed.append(str(vehicle_id))
        if str(vehicle_id) == "1007":
            raise RuntimeError("simulated failure")
        return {
            "busy": False,
            "vehicle_id": str(vehicle_id),
            "result": {"status": "healthy"},
            "sent": False,
        }

    def process_vehicle(self, vehicle_id):
        self.processed.append(str(vehicle_id))
        if str(vehicle_id) == "1007":
            raise RuntimeError("simulated failure")
        return {
            "busy": False,
            "vehicle_id": str(vehicle_id),
            "result": {"status": "healthy"},
        }


class FakeHostRepository:
    def __init__(self):
        self.calls = 0

    def get_active_vehicle_ids(self):
        self.calls += 1
        return ["1002", "1007", "1050"]


class HealthWorkerTests(unittest.TestCase):
    def test_discovers_vehicles_and_processes_each_independently(self):
        runner = FakeRunner()
        repository = FakeHostRepository()
        worker = PeriodicHealthWorker(
            runner=runner,
            host_repository=repository,
        )

        results = worker.run_once()

        self.assertEqual(repository.calls, 1)
        self.assertEqual(
            runner.processed,
            ["1002", "1007", "1050"],
        )
        self.assertEqual(len(results), 3)
        self.assertIn("error", results[1])
        self.assertEqual(results[2]["result"]["status"], "healthy")
        self.assertFalse(results[0]["sent"])

    def test_explicit_vehicle_list_skips_discovery(self):
        runner = FakeRunner()
        repository = FakeHostRepository()
        worker = PeriodicHealthWorker(
            runner=runner,
            host_repository=repository,
        )

        worker.run_once(["1050"])

        self.assertEqual(repository.calls, 0)
        self.assertEqual(runner.processed, ["1050"])


if __name__ == "__main__":
    unittest.main()
