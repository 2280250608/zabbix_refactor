# -*- coding: utf-8 -*-
"""
مسئولیت: آزمون سرویس هماهنگی هشدارهای Reboot و Overnight.
وظایف: بررسی کشف خودرو، تشخیص هشدار، نگهداری Pending و وضعیت Problem.
وابستگی‌ها: unittest و Fakeهای مستقل.
محدودیت: هیچ اتصال واقعی یا عملیات تغییردهنده‌ای در Zabbix انجام نمی‌شود.
"""

import unittest

from application.alerts.reboot_service import RebootAlertService


class FakeHostRepository:
    def __init__(self):
        self.hosts = {
            "1050": {
                "hostid": "10648",
                "host": "1050",
                "name": "Vehicle 1050",
                "status": "0",
            }
        }

    def get_active_vehicle_ids(self):
        return list(self.hosts)

    def get_by_name(self, name):
        return self.hosts.get(str(name))


class FakeTriggerRepository:
    def __init__(self):
        self.mapping = {
            ("10648", "reboot"): {"triggerid": "501"},
            ("10648", "overnight"): {"triggerid": "502"},
        }

    def get_fleet_alert_triggers(self, host_ids):
        return {
            key: value
            for key, value in self.mapping.items()
            if key[0] in host_ids
        }


class FakeEventRepository:
    def __init__(self, problems=None):
        self.problems = problems or []

    def get_active_problems(self, trigger_ids):
        return [
            problem for problem in self.problems
            if str(problem.get("objectid")) in trigger_ids
        ]


class FakeUptimeService:
    def __init__(self, uptime):
        self.uptime = uptime

    def get_uptime(self, host_id):
        return dict(self.uptime)


class FakeStateRepository:
    def __init__(self, records=None):
        self.records = records or {}
        self.saved = []

    def get_vehicle(self, vehicle_id):
        record = self.records.get(str(vehicle_id))
        return dict(record) if record is not None else None

    def save_vehicle(self, vehicle_id, record):
        self.records[str(vehicle_id)] = dict(record)
        self.saved.append(str(vehicle_id))
        return dict(record)


def make_service(
    uptime=None,
    previous=None,
    problems=None,
):
    host_repository = FakeHostRepository()
    trigger_repository = FakeTriggerRepository()
    event_repository = FakeEventRepository(problems)
    uptime_service = FakeUptimeService(uptime or {
        "fresh": True,
        "last_update": 1795518000,
        "age_seconds": 0,
        "uptime_seconds": 100,
        "itemid": "48238",
    })
    state_repository = FakeStateRepository(previous)

    service = RebootAlertService(
        host_repository=host_repository,
        trigger_repository=trigger_repository,
        event_repository=event_repository,
        uptime_service=uptime_service,
        state_repository=state_repository,
    )

    return service, state_repository


class RebootAlertServiceTests(unittest.TestCase):

    def test_first_sample_initializes_state(self):
        service, state = make_service()

        result = service.run_once()

        self.assertEqual(result["vehicle_count"], 1)
        self.assertEqual(result["detected_count"], 0)
        self.assertEqual(state.records["1050"]["last_sample_itemid"], "48238")

    def test_detected_reboot_is_kept_pending_without_marking_sent(self):
        clock = 1795518000
        service, state = make_service(
            uptime={
                "fresh": True,
                "last_update": clock,
                "age_seconds": 0,
                "uptime_seconds": 100,
                "itemid": "48238",
            },
            previous={
                "1050": {
                    "last_sample_clock": clock - 300,
                    "last_sample_uptime": 1000,
                    "last_sample_itemid": "48238",
                    "last_reboot_alert_boot": None,
                    "last_overnight_alert_boot": None,
                    "legacy_extra": "preserve",
                }
            },
        )

        result = service.run_once()
        record = state.records["1050"]

        self.assertIn("reboot", result["vehicles"][0]["newly_detected"])
        self.assertIn("reboot", record["pending_alerts"])
        self.assertIsNone(record["last_reboot_alert_boot"])
        self.assertEqual(record["legacy_extra"], "preserve")

    def test_pending_alert_survives_same_sample_next_cycle(self):
        clock = 1795518000
        previous = {
            "last_sample_clock": clock,
            "last_sample_uptime": 100,
            "last_sample_itemid": "48238",
            "last_boot_timestamp": clock - 100,
            "last_reboot_alert_boot": None,
            "last_overnight_alert_boot": None,
            "pending_alerts": {
                "reboot": {
                    "boot_timestamp": clock - 100,
                    "detected_at": clock,
                }
            },
        }
        service, state = make_service(
            uptime={
                "fresh": True,
                "last_update": clock,
                "age_seconds": 0,
                "uptime_seconds": 100,
                "itemid": "48238",
            },
            previous={"1050": previous},
        )

        result = service.run_once()

        self.assertEqual(result["detected_count"], 0)
        self.assertIn("reboot", state.records["1050"]["pending_alerts"])
        self.assertIsNone(state.records["1050"]["last_reboot_alert_boot"])

    def test_active_problem_is_reported_from_zabbix(self):
        service, _ = make_service(
            problems=[{
                "eventid": "9001",
                "objectid": "501",
                "clock": 1795517900,
            }]
        )

        result = service.run_once()
        alert = result["vehicles"][0]["reboot_alert"]

        self.assertTrue(alert["active"])
        self.assertEqual(alert["eventid"], "9001")
        self.assertEqual(alert["alert_type"], "reboot")

    def test_inactive_problem_is_not_inferred_from_local_state(self):
        service, _ = make_service(
            previous={
                "1050": {
                    "last_sample_clock": 1795518000,
                    "last_sample_uptime": 100,
                    "last_sample_itemid": "48238",
                    "alerts": {
                        "reboot": {
                            "active": True,
                            "eventid": "old-event",
                        }
                    },
                }
            }
        )

        result = service.run_once()

        self.assertEqual(
            result["vehicles"][0]["reboot_alert"],
            {"active": False},
        )

    def test_stale_uptime_does_not_update_sample(self):
        previous_record = {
            "last_sample_clock": 1000,
            "last_sample_uptime": 500,
            "last_sample_itemid": "old-item",
            "custom": "keep",
        }
        service, state = make_service(
            uptime={"fresh": False},
            previous={"1050": previous_record},
        )

        result = service.run_once()

        self.assertFalse(result["vehicles"][0]["sample_updated"])
        self.assertEqual(state.records["1050"], previous_record)
        self.assertEqual(state.saved, [])


if __name__ == "__main__":
    unittest.main()
