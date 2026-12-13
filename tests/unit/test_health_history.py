# -*- coding: utf-8 -*-

import unittest
from datetime import datetime
from unittest.mock import Mock

from application.reports.service import ReportService


class HealthHistoryTests(unittest.TestCase):

    def setUp(self):
        self.now = int(datetime(2026, 1, 2, 12, 0, 0).timestamp())

        self.host_repository = Mock()
        self.host_repository.get_hosts_by_group.return_value = [
            {"hostid": "1", "host": "1050", "name": "Vehicle 1050"},
        ]

        self.report_repository = Mock()
        self.report_repository.get_report_items.return_value = [
            {
                "itemid": "500",
                "hostid": "1",
                "name": "Vehicle: Overall Health",
                "status": "0",
                "value_type": "3",
            },
        ]
        self.report_repository.get_latest_history_before.return_value = (
            {},
            False,
        )
        self.report_repository.get_history_windowed.return_value = ([], False)

        self.service = ReportService(
            host_repository=self.host_repository,
            report_repository=self.report_repository,
            clock=lambda: self.now,
        )

    def test_returns_daily_history_and_preserves_disconnected_status(self):
        self.report_repository.get_history_windowed.return_value = (
            [
                {
                    "itemid": "500",
                    "clock": self.now - 60,
                    "value": "3",
                },
            ],
            False,
        )

        result = self.service.get_health_history("24h", "1050")

        self.assertEqual(result["range"], "24h")
        self.assertEqual(result["vehicle"]["id"], "1050")
        self.assertEqual(result["vehicle"]["name"], "Vehicle 1050")
        self.assertEqual(len(result["labels"]), 1)
        self.assertEqual(
            result["vehicle"]["points"][0]["status"],
            "disconnected",
        )
        self.assertEqual(result["fleet"]["unknown"], [1])
        self.assertEqual(result["truncated"], False)

    def test_baseline_search_is_not_limited_to_one_day(self):
        start = int(datetime.fromtimestamp(self.now).replace(
            hour=0, minute=0, second=0, microsecond=0
        ).timestamp())
        start -= 6 * 86400
        old_baseline = start - 500000

        self.report_repository.get_latest_history_before.return_value = (
            {"500": (old_baseline, "0")},
            False,
        )

        result = self.service.get_health_history("7d", "1050")

        self.report_repository.get_latest_history_before.assert_called_once()
        baseline_call = (
            self.report_repository.get_latest_history_before.call_args
        )
        self.assertEqual(baseline_call.kwargs["end"], start)
        self.assertEqual(len(result["labels"]), 7)
        self.assertEqual(result["vehicle"]["points"][0]["status"], "unknown")

    def test_invalid_range_falls_back_to_24_hours(self):
        result = self.service.get_health_history("invalid")

        self.assertEqual(result["range"], "24h")
        self.assertEqual(len(result["labels"]), 1)

    def test_missing_selected_vehicle_has_no_vehicle_points(self):
        result = self.service.get_health_history("24h", "9999")

        self.assertEqual(result["vehicle"]["id"], "9999")
        self.assertIsNone(result["vehicle"]["name"])
        self.assertEqual(result["vehicle"]["points"], [])


if __name__ == "__main__":
    unittest.main()
