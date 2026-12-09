# -*- coding: utf-8 -*-
import unittest
from unittest.mock import Mock

from application.reports.service import ReportService


class StartupReportServiceTests(unittest.TestCase):
    def setUp(self):
        self.now = 1800000000
        self.hosts = [
            {"hostid": "1", "host": "1050", "name": "Vehicle 1050"},
            {"hostid": "2", "host": "1051", "name": "Vehicle 1051"},
        ]
        self.hosts_repo = Mock()
        self.hosts_repo.get_hosts_by_group.return_value = self.hosts
        self.repo = Mock()
        self.repo.get_report_items.return_value = []
        self.repo.get_history.return_value = []
        self.service = ReportService(
            self.hosts_repo, self.repo, clock=lambda: self.now
        )

    def test_hardware_uptime_has_priority(self):
        self.repo.get_report_items.return_value = [
            {"itemid": "11", "hostid": "1",
             "key_": "system.net.uptime[sysUpTime.0]"},
            {"itemid": "12", "hostid": "1",
             "key_": "system.hw.uptime[hrSystemUptime.0]"},
        ]
        self.service.get_startup_report()
        self.assertEqual(
            self.repo.get_history.call_args.kwargs["item_ids"], ["12"]
        )

    def test_network_uptime_is_fallback(self):
        self.repo.get_report_items.return_value = [
            {"itemid": "21", "hostid": "2",
             "key_": "system.net.uptime[sysUpTime.0]"},
        ]
        self.service.get_startup_report()
        self.assertEqual(
            self.repo.get_history.call_args.kwargs["item_ids"], ["21"]
        )

    def test_detects_restart(self):
        base = self.now - 1000
        self.repo.get_report_items.return_value = [
            {"itemid": "11", "hostid": "1",
             "key_": "system.hw.uptime[hrSystemUptime.0]"},
        ]
        self.repo.get_history.return_value = [
            {"itemid": "11", "clock": str(base), "value": "100"},
            {"itemid": "11", "clock": str(base + 60), "value": "160"},
            {"itemid": "11", "clock": str(base + 120), "value": "10"},
        ]
        result = self.service.get_startup_report()
        self.assertEqual(result["rows"], [{
            "vehicle_id": "1050",
            "vehicle_name": "Vehicle 1050",
            "startup_timestamp": base + 110,
        }])

    def test_ignores_malformed_and_negative_samples(self):
        base = self.now - 1000
        self.repo.get_report_items.return_value = [
            {"itemid": "11", "hostid": "1",
             "key_": "system.hw.uptime[hrSystemUptime.0]"},
        ]
        self.repo.get_history.return_value = [
            {"itemid": "11", "clock": "bad", "value": "100"},
            {"itemid": "11", "clock": str(base), "value": "-1"},
            {"itemid": "11", "clock": str(base + 60), "value": "160"},
        ]
        self.assertEqual(self.service.get_startup_report()["rows"], [])

    def test_cache_expires_after_sixty_seconds(self):
        self.repo.get_report_items.return_value = [
            {"itemid": "11", "hostid": "1",
             "key_": "system.hw.uptime[hrSystemUptime.0]"},
        ]
        self.service.get_startup_report()
        self.service.get_startup_report()
        self.repo.get_report_items.assert_called_once()
        self.now += 61
        self.service.get_startup_report()
        self.assertEqual(self.repo.get_report_items.call_count, 2)

    def test_empty_hosts_skip_repository_queries(self):
        self.hosts_repo.get_hosts_by_group.return_value = []
        result = self.service.get_startup_report()
        self.assertEqual(result["rows"], [])
        self.repo.get_report_items.assert_not_called()
        self.repo.get_history.assert_not_called()

    def test_vehicle_and_inclusive_time_filters(self):
        base = self.now - 1000
        self.repo.get_report_items.return_value = [
            {"itemid": "11", "hostid": "1",
             "key_": "system.hw.uptime[hrSystemUptime.0]"},
            {"itemid": "21", "hostid": "2",
             "key_": "system.hw.uptime[hrSystemUptime.0]"},
        ]
        self.repo.get_history.return_value = [
            {"itemid": "11", "clock": str(base), "value": "100"},
            {"itemid": "11", "clock": str(base + 60), "value": "10"},
            {"itemid": "21", "clock": str(base + 100), "value": "100"},
            {"itemid": "21", "clock": str(base + 160), "value": "10"},
        ]
        event_time = base + 150
        result = self.service.get_startup_report({
            "vehicle_id": "1051",
            "from": str(event_time),
            "to": str(event_time),
        })
        self.assertEqual(len(result["rows"]), 1)
        self.assertEqual(result["rows"][0]["vehicle_id"], "1051")
        self.assertEqual(result["rows"][0]["startup_timestamp"], event_time)

    def test_rejects_invalid_vehicle(self):
        with self.assertRaises(ValueError):
            self.service.get_startup_report({"vehicle_id": "../1050"})

    def test_rejects_invalid_date(self):
        with self.assertRaises(ValueError):
            self.service.get_startup_report({"from": "not-a-date"})

    def test_rejects_date_before_retention(self):
        with self.assertRaises(ValueError):
            self.service.get_startup_report({
                "from": str(self.now - 7 * 86400 - 1)
            })

    def test_rejects_start_after_end(self):
        with self.assertRaises(ValueError):
            self.service.get_startup_report({
                "from": str(self.now - 100),
                "to": str(self.now - 200),
            })

    def test_rejects_future_start(self):
        with self.assertRaises(ValueError):
            self.service.get_startup_report({"from": str(self.now + 1)})


if __name__ == "__main__":
    unittest.main()
