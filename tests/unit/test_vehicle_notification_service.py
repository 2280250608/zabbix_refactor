"""
مسئولیت: آزمون هماهنگی بازیابی مشکلات و ارسال اعلان خودرو.

وابستگی‌ها: unittest و سرویس‌های داخلی اعلان.
محدودیت: تمام Providerها ساختگی هستند و هیچ پیام واقعی ارسال نمی‌شود.
"""

import unittest

from application.notifications.service import NotificationService
from application.notifications.vehicle_service import VehicleNotificationService


class FakeProblemService:
    def __init__(self, problems=None, error=None):
        self.problems = problems if problems is not None else []
        self.error = error
        self.calls = []

    def get_active_problems(self, vehicle_id):
        self.calls.append(vehicle_id)
        if self.error:
            raise self.error
        return self.problems


class FakeFleetService:
    def __init__(self, vehicle=None, error=None):
        self.vehicle = vehicle or {}
        self.error = error
        self.calls = []

    def get_vehicle(self, vehicle_id):
        self.calls.append(vehicle_id)
        if self.error:
            raise self.error
        return self.vehicle


class FakeProvider:
    name = "fake"

    def __init__(self):
        self.calls = []

    def send_message(self, message):
        self.calls.append(message)
        return "message-101"


class FakeAudit:
    def __init__(self):
        self.records = []

    def record(self, **kwargs):
        self.records.append(kwargs)


class VehicleNotificationServiceTests(unittest.TestCase):

    def make_service(
        self, problems=None, error=None, fleet_service=None
    ):
        problem_service = FakeProblemService(problems, error)
        provider = FakeProvider()
        audit = FakeAudit()
        notification_service = NotificationService(provider, audit)

        service = VehicleNotificationService(
            problem_service,
            notification_service,
            fleet_service=fleet_service,
        )

        return service, problem_service, provider, audit

    def test_active_problems_are_sent_as_persian_message(self):
        problems = [
            {
                "objectid": "5001",
                "name": "Mikrotik: Unavailable by ICMP ping",
                "severity": 4,
                "clock": "1795500000",
            },
            {
                "objectid": "5002",
                "name": "NVR: Device unreachable",
                "severity": 5,
                "clock": "1795500100",
            },
        ]

        service, problem_service, provider, audit = self.make_service(problems)

        result = service.send_vehicle_problems(
            "1050",
            actor={"user_id": "3", "username": "operator"},
        )

        self.assertTrue(result.success)
        self.assertTrue(result.sent)
        self.assertEqual(result.problem_count, 1)
        self.assertEqual(result.message_id, "message-101")

        self.assertEqual(problem_service.calls, ["1050"])
        self.assertEqual(len(provider.calls), 1)
        self.assertIn("گزارش مشکلات فعال خودرو", provider.calls[0])
        self.assertIn("خودرو: 1050", provider.calls[0])
        self.assertIn("تعداد مشکلات: 1", provider.calls[0])
        self.assertIn("ارتباط شبکه‌ای با روتر برقرار نیست", provider.calls[0])
        self.assertNotIn("دستگاه ضبط تصاویر", provider.calls[0])

        self.assertEqual(len(audit.records), 1)
        self.assertEqual(audit.records[0]["vehicle_id"], "1050")
        self.assertEqual(audit.records[0]["problem_count"], 1)
        self.assertEqual(audit.records[0]["sent"], True)


    def test_all_problems_are_sent_when_router_is_not_disconnected(self):
        problems = [
            {
                "name": "NVR: Device unreachable",
                "severity": 5,
                "clock": "1795500000",
            },
            {
                "name": "Camera 2: Unreachable",
                "severity": 4,
                "clock": "1795500100",
            },
        ]

        service, _, provider, audit = self.make_service(problems)
        result = service.send_vehicle_problems("1050")

        self.assertTrue(result.sent)
        self.assertEqual(result.problem_count, 2)
        self.assertIn("تعداد مشکلات: 2", provider.calls[0])
        self.assertIn("دستگاه ضبط تصاویر", provider.calls[0])
        self.assertIn("دوربین شماره 2", provider.calls[0])
        self.assertEqual(audit.records[0]["problem_count"], 2)

    def test_router_disconnect_title_with_event_prefix_is_detected(self):
        problems = [
            {
                "name": "#12345: Mikrotik: Unavailable by ICMP ping",
                "severity": 4,
                "clock": "1795500000",
            },
            {
                "name": "NVR: Device unreachable",
                "severity": 5,
                "clock": "1795500100",
            },
        ]

        service, _, provider, _ = self.make_service(problems)
        result = service.send_vehicle_problems("1050")

        self.assertEqual(result.problem_count, 1)
        self.assertIn("تعداد مشکلات: 1", provider.calls[0])
        self.assertNotIn("دستگاه ضبط تصاویر", provider.calls[0])

    def test_severe_instability_suppresses_all_other_problems(self):
        problems = [
            {
                "name": "Mikrotik: Unavailable by ICMP ping",
                "severity": 4,
                "clock": "1795500000",
            },
            {
                "name": "NVR: Device unreachable",
                "severity": 5,
                "clock": "1795500100",
            },
            {
                "name": "Camera 2: Unreachable",
                "severity": 4,
                "clock": "1795500200",
            },
        ]
        fleet_service = FakeFleetService({
            "equipment": {
                "router": {
                    "severe_network_instability": {
                        "severe": True,
                        "start_clock": "1795500000",
                    }
                }
            }
        })

        service, _, provider, audit = self.make_service(
            problems, fleet_service=fleet_service
        )
        result = service.send_vehicle_problems("1050")

        self.assertTrue(result.sent)
        self.assertEqual(result.problem_count, 1)
        self.assertEqual(fleet_service.calls, ["1050"])
        self.assertIn("ناپایداری شدید شبکه", provider.calls[0])
        self.assertNotIn("ارتباط شبکه‌ای با روتر برقرار نیست", provider.calls[0])
        self.assertNotIn("دستگاه ضبط تصاویر", provider.calls[0])
        self.assertNotIn("دوربین شماره 2", provider.calls[0])
        self.assertEqual(audit.records[0]["problem_count"], 1)

    def test_normal_health_keeps_existing_notification_filter(self):
        problems = [
            {
                "name": "NVR: Device unreachable",
                "severity": 5,
                "clock": "1795500000",
            },
            {
                "name": "Camera 2: Unreachable",
                "severity": 4,
                "clock": "1795500100",
            },
        ]
        fleet_service = FakeFleetService({
            "equipment": {
                "router": {
                    "severe_network_instability": {
                        "severe": False,
                    }
                }
            }
        })

        service, _, provider, _ = self.make_service(
            problems, fleet_service=fleet_service
        )
        result = service.send_vehicle_problems("1050")

        self.assertTrue(result.sent)
        self.assertEqual(result.problem_count, 2)
        self.assertIn("دستگاه ضبط تصاویر", provider.calls[0])
        self.assertIn("دوربین شماره 2", provider.calls[0])

    def test_health_evaluation_error_prevents_notification(self):
        fleet_service = FakeFleetService(
            error=RuntimeError("health evaluation failed")
        )
        service, _, provider, audit = self.make_service(
            [{"name": "NVR: Device unreachable"}],
            fleet_service=fleet_service,
        )

        with self.assertRaisesRegex(
            RuntimeError, "health evaluation failed"
        ):
            service.send_vehicle_problems("1050")

        self.assertEqual(provider.calls, [])
        self.assertEqual(audit.records[0]["status"], "failed")

    def test_no_active_problems_does_not_call_provider(self):
        service, _, provider, audit = self.make_service([])

        result = service.send_vehicle_problems("1050")

        self.assertTrue(result.success)
        self.assertFalse(result.sent)
        self.assertEqual(result.problem_count, 0)
        self.assertEqual(provider.calls, [])
        self.assertEqual(len(audit.records), 1)
        self.assertFalse(audit.records[0]["sent"])

    def test_problem_retrieval_error_is_propagated(self):
        service, _, provider, audit = self.make_service(
            error=RuntimeError("Zabbix read failed")
        )

        with self.assertRaisesRegex(RuntimeError, "Zabbix read failed"):
            service.send_vehicle_problems("1050")

        self.assertEqual(provider.calls, [])
        self.assertEqual(len(audit.records), 1)

        record = audit.records[0]
        self.assertEqual(record["vehicle_id"], "1050")
        self.assertEqual(record["problem_count"], 0)
        self.assertEqual(record["status"], "failed")
        self.assertFalse(record["sent"])
        self.assertEqual(record["error_type"], "RuntimeError")
        self.assertEqual(record["notification_type"], "vehicle_problems")

    def test_invalid_vehicle_id_is_rejected_before_retrieval(self):
        service, problem_service, provider, _ = self.make_service()

        with self.assertRaises(ValueError):
            service.send_vehicle_problems("vehicle-1050")

        self.assertEqual(problem_service.calls, [])
        self.assertEqual(provider.calls, [])

    def test_invalid_problem_response_is_rejected(self):
        service, _, provider, _ = self.make_service(
            problems={"unexpected": "response"}
        )

        with self.assertRaises(RuntimeError):
            service.send_vehicle_problems("1050")

        self.assertEqual(provider.calls, [])

    def test_provider_failure_is_returned_as_notification_result(self):
        class FailedProvider(FakeProvider):
            def send_message(self, message):
                self.calls.append(message)
                raise RuntimeError("provider unavailable")

        problem_service = FakeProblemService([
            {
                "name": "NVR: Device unreachable",
                "severity": 4,
                "clock": "1795500000",
            }
        ])
        provider = FailedProvider()
        notification_service = NotificationService(provider)

        service = VehicleNotificationService(
            problem_service,
            notification_service,
        )

        result = service.send_vehicle_problems("1050")

        self.assertFalse(result.success)
        self.assertFalse(result.sent)
        self.assertEqual(result.error_type, "RuntimeError")
        self.assertEqual(len(provider.calls), 1)


if __name__ == "__main__":
    unittest.main()
