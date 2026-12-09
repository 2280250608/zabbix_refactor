"""
مسئولیت: آزمون سرویس بازیابی مشکلات فعال خودرو.
وابستگی‌ها: unittest و VehicleProblemService.
محدودیت: Repositoryها شبیه‌سازی شده‌اند؛ هیچ ارتباطی با Zabbix یا شبکه ندارد.
"""

import unittest

from application.notifications.problem_service import VehicleProblemService


class FakeHostRepository:
    def __init__(self, host=None, error=None):
        self.host = host
        self.error = error
        self.calls = []

    def get_by_name(self, name):
        self.calls.append(name)
        if self.error:
            raise self.error
        return self.host


class FakeTriggerRepository:
    def __init__(self, triggers=None):
        self.triggers = triggers or []
        self.calls = []

    def get_by_host(self, host_id, monitored=False):
        self.calls.append((host_id, monitored))
        return self.triggers


class FakeEventRepository:
    def __init__(self, problems=None):
        self.problems = problems or []
        self.calls = []

    def get_active_problems(self, trigger_ids):
        self.calls.append(list(trigger_ids))
        return self.problems


class VehicleProblemServiceTests(unittest.TestCase):

    def make_service(self, host=None, triggers=None, problems=None, error=None):
        hosts = FakeHostRepository(host, error=error)
        trigger_repo = FakeTriggerRepository(triggers)
        events = FakeEventRepository(problems)
        service = VehicleProblemService(hosts, trigger_repo, events)
        return service, hosts, trigger_repo, events

    def test_returns_active_problems_for_vehicle(self):
        service, hosts, triggers, events = self.make_service(
            host={
                "hostid": "10648",
                "host": "1050",
                "status": "0",
            },
            triggers=[
                {"triggerid": "7001"},
                {"triggerid": "7002"},
            ],
            problems=[
                {
                    "eventid": "9001",
                    "objectid": "7001",
                    "clock": "1795500000",
                    "name": "Camera 2: Unreachable",
                    "severity": "4",
                },
                {
                    "eventid": "9002",
                    "objectid": "9999",
                    "clock": "1795500000",
                    "name": "Unrelated problem",
                    "severity": "3",
                },
            ],
        )

        result = service.get_active_problems("1050")

        self.assertEqual(len(result), 1)
        self.assertEqual(result[0]["eventid"], "9001")
        self.assertEqual(result[0]["triggerid"], "7001")
        self.assertEqual(result[0]["hostid"], "10648")
        self.assertEqual(triggers.calls, [("10648", True)])
        self.assertEqual(events.calls, [["7001", "7002"]])
        self.assertEqual(hosts.calls, ["1050"])

    def test_missing_host_is_rejected(self):
        service, _, triggers, events = self.make_service()

        with self.assertRaisesRegex(ValueError, "خودرو یافت نشد"):
            service.get_active_problems("1050")

        self.assertEqual(triggers.calls, [])
        self.assertEqual(events.calls, [])

    def test_disabled_host_is_rejected(self):
        service, _, triggers, events = self.make_service(
            host={"hostid": "10648", "status": "1"}
        )

        with self.assertRaisesRegex(ValueError, "غیرفعال"):
            service.get_active_problems("1050")

        self.assertEqual(triggers.calls, [])
        self.assertEqual(events.calls, [])

    def test_invalid_vehicle_id_is_rejected(self):
        service, hosts, _, _ = self.make_service()

        with self.assertRaises(ValueError):
            service.get_active_problems("car-1050")

        self.assertEqual(hosts.calls, [])

    def test_no_triggers_returns_empty_without_problem_query(self):
        service, _, triggers, events = self.make_service(
            host={"hostid": "10648", "status": "0"},
            triggers=[],
        )

        self.assertEqual(service.get_active_problems("1050"), [])
        self.assertEqual(triggers.calls, [("10648", True)])
        self.assertEqual(events.calls, [])

    def test_duplicate_trigger_ids_are_removed(self):
        service, _, _, events = self.make_service(
            host={"hostid": "10648", "status": "0"},
            triggers=[
                {"triggerid": "7001"},
                {"triggerid": "7001"},
            ],
            problems=[],
        )

        self.assertEqual(service.get_active_problems("1050"), [])
        self.assertEqual(events.calls, [["7001"]])

    def test_build_message_uses_persian_template(self):
        service, _, _, _ = self.make_service(
            host={"hostid": "10648", "status": "0"},
            triggers=[{"triggerid": "7001"}],
            problems=[{
                "eventid": "9001",
                "objectid": "7001",
                "clock": "invalid",
                "name": "Camera 2: Unreachable",
                "severity": "4",
            }],
        )

        message = service.build_message("1050")

        self.assertIn("خودرو: 1050", message)
        self.assertIn("تعداد مشکلات: 1", message)
        self.assertIn("ارتباط با دوربین شماره 2 قطع شده است", message)

    def test_ambiguous_host_error_is_propagated(self):
        service, _, _, _ = self.make_service(
            error=RuntimeError("ambiguous host")
        )

        with self.assertRaisesRegex(RuntimeError, "ambiguous host"):
            service.get_active_problems("1050")


if __name__ == "__main__":
    unittest.main()
