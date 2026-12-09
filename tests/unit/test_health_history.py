# -*- coding: utf-8 -*-

import unittest
from datetime import datetime, timedelta
from unittest.mock import Mock

from application.reports.service import ReportService


class HealthHistoryTests(unittest.TestCase):

    def setUp(self):
        self.now = int(datetime(2026, 11, 25, 12, 0).timestamp())
        self.host_repository = Mock()
        self.report_repository = Mock()

        self.host_repository.get_hosts_by_group.return_value = [
            {
                "hostid": "100",
                "host": "1050",
                "name": "Vehicle 1050",
            }
        ]

        self.report_repository.get_report_items.return_value = [
            {
                "itemid": "500",
                "hostid": "100",
                "name": "Vehicle: Overall Health",
                "value_type": "3",
                "status": "0",
            }
        ]

        self.service = ReportService(
            host_repository=self.host_repository,
            report_repository=self.report_repository,
            clock=lambda: self.now,
        )

    def test_returns_daily_history_and_preserves_disconnected_status(self):
        self.report_repository.get_history.side_effect = [
            [],
            [{
                "itemid": "500",
                "clock": self.now - 60,
                "value": "3",
            }],
        ]

        result = self.service.get_health_history(
            "24h",
            "1050",
        )

        self.assertEqual(result["range"], "24h")
        self.assertEqual(result["vehicle_count"], 1)
        self.assertEqual(result["vehicle"]["id"], "1050")
        self.assertEqual(result["vehicle"]["name"], "Vehicle 1050")
        self.assertEqual(
            result["vehicle"]["points"],
            [{"time": self.now, "status": "disconnected"}],
        )
        self.assertEqual(result["fleet"]["unknown"], [1])
        self.assertEqual(result["fleet"]["healthy"], [0])
        self.assertEqual(result["fleet"]["problem"], [0])
        self.assertFalse(result["truncated"])

    def test_baseline_search_is_not_limited_to_one_day(self):
        today = datetime.fromtimestamp(self.now).date()
        first_day = today - timedelta(days=6)
        start = int(datetime.combine(
            first_day, datetime.min.time()
        ).timestamp())

        old_baseline = start - 500000

        self.report_repository.get_history.side_effect = [
            [{
                "itemid": "500",
                "clock": old_baseline,
                "value": "0",
            }],
            [],
        ]

        result = self.service.get_health_history("7d", "1050")

        first_call = self.report_repository.get_history.call_args_list[0]
        self.assertEqual(first_call.kwargs["start"], 0)
        self.assertEqual(first_call.kwargs["end"], start - 1)
        self.assertEqual(len(result["labels"]), 7)
        self.assertEqual(result["fleet"]["unknown"], [1] * 7)

    def test_invalid_range_falls_back_to_24_hours(self):
        self.report_repository.get_history.side_effect = [[], []]

        result = self.service.get_health_history("invalid")

        self.assertEqual(result["range"], "24h")
        self.assertEqual(len(result["labels"]), 1)

    def test_missing_selected_vehicle_has_no_vehicle_points(self):
        self.report_repository.get_history.side_effect = [[], []]

        result = self.service.get_health_history(
            "24h",
            "9999",
        )

        self.assertEqual(result["vehicle"]["id"], "9999")
        self.assertIsNone(result["vehicle"]["name"])
        self.assertEqual(result["vehicle"]["points"], [])


if __name__ == "__main__":
    unittest.main()
