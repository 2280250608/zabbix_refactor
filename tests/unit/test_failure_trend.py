# -*- coding: utf-8 -*-

import unittest
import time
from concurrent.futures import ThreadPoolExecutor
from unittest.mock import Mock
from datetime import datetime, timedelta

from application.reports.failure_trend import build_failure_trend
from application.reports.service import ReportService


class FailureTrendTests(unittest.TestCase):

    def setUp(self):
        self.now = int(datetime(2026, 11, 25, 12, 0).timestamp())
        self.today = datetime.fromtimestamp(self.now).date()

    def ts(self, day_offset, hour, minute=0):
        value = self.today + timedelta(days=day_offset)
        return int(datetime(
            value.year, value.month, value.day, hour, minute
        ).timestamp())

    def build(self, rows, vehicle_options=None, truncated=False):
        return build_failure_trend({
            "rows": rows,
            "vehicle_options": vehicle_options or [],
            "truncated": truncated,
        }, self.now)

    def test_returns_seven_days_and_persian_weekdays(self):
        result = self.build([])

        self.assertEqual(len(result["days"]), 7)
        self.assertEqual(
            result["days"][-1]["date"],
            self.today.isoformat()
        )
        self.assertEqual(
            result["days"][-1]["label"],
            "چهارشنبه"
        )

    def test_counts_failure_and_recovery(self):
        result = self.build([
            {
                "itemid": "100",
                "vehicle_id": "1050",
                "status": "problem",
                "start": self.ts(0, 9),
                "end": self.ts(0, 10),
                "failure_state": "recovered",
            },
            {
                "itemid": "100",
                "vehicle_id": "1050",
                "status": "healthy",
                "start": self.ts(0, 10),
                "end": self.ts(0, 11),
                "failure_state": "",
            },
        ])

        day = result["days"][-1]
        self.assertEqual(day["failures"], 1)
        self.assertEqual(day["recoveries"], 1)
        self.assertEqual(result["problem_events"], 1)
        self.assertEqual(result["recovery_events"], 1)
        self.assertEqual(result["long_failures"], 1)
        self.assertEqual(result["long_recoveries"], 1)

    def test_unknown_does_not_close_active_failure(self):
        result = self.build([
            {
                "itemid": "101",
                "vehicle_id": "1050",
                "status": "problem",
                "start": self.ts(0, 8),
                "end": self.ts(0, 9),
                "failure_state": "ongoing",
            },
            {
                "itemid": "101",
                "vehicle_id": "1050",
                "status": "unknown",
                "start": self.ts(0, 9),
                "end": self.ts(0, 10),
                "failure_state": "",
            },
        ])

        self.assertEqual(result["problem_events"], 1)
        self.assertEqual(result["recovery_events"], 0)
        self.assertEqual(result["open_problems"], 1)

    def test_unknown_then_healthy_recovers_same_failure(self):
        result = self.build([
            {
                "itemid": "104",
                "vehicle_id": "1050",
                "status": "problem",
                "start": self.ts(0, 8),
                "end": self.ts(0, 9),
                "failure_state": "ongoing",
            },
            {
                "itemid": "104",
                "vehicle_id": "1050",
                "status": "unknown",
                "start": self.ts(0, 9),
                "end": self.ts(0, 10),
                "failure_state": "",
            },
            {
                "itemid": "104",
                "vehicle_id": "1050",
                "status": "healthy",
                "start": self.ts(0, 10),
                "end": self.ts(0, 11),
                "failure_state": "",
            },
        ])

        self.assertEqual(result["problem_events"], 1)
        self.assertEqual(result["recovery_events"], 1)
        self.assertEqual(result["open_problems"], 0)
        self.assertEqual(result["long_failures"], 1)
        self.assertEqual(result["long_recoveries"], 1)

    def test_counts_open_problem(self):
        result = self.build([
            {
                "itemid": "102",
                "vehicle_id": "1050",
                "status": "problem",
                "start": self.ts(0, 8),
                "end": self.ts(0, 10),
                "failure_state": "ongoing",
            },
        ])

        self.assertEqual(result["problem_events"], 1)
        self.assertEqual(result["open_problems"], 1)

    def test_counts_carried_failure_from_previous_day(self):
        result = self.build([
            {
                "itemid": "103",
                "vehicle_id": "1050",
                "status": "problem",
                "start": self.ts(-1, 20),
                "end": self.ts(0, 9),
                "failure_state": "recovered",
            },
            {
                "itemid": "103",
                "vehicle_id": "1050",
                "status": "healthy",
                "start": self.ts(0, 9),
                "end": self.ts(0, 10),
                "failure_state": "",
            },
        ])

        self.assertEqual(result["days"][-1]["carried_failures"], 1)
        self.assertEqual(result["days"][-1]["failures"], 0)
        self.assertEqual(result["days"][-1]["recoveries"], 1)

    def test_carried_failure_is_not_counted_as_new_failure(self):
        window_start = self.ts(-6, 0)
        recovery = self.ts(-5, 10)
        result = self.build([
            {
                "itemid": "carried-1",
                "vehicle_id": "1050",
                "status": "problem",
                "start": window_start,
                "end": recovery,
                "failure_state": "recovered",
                "carried_from_before": True,
            },
            {
                "itemid": "carried-1",
                "vehicle_id": "1050",
                "status": "healthy",
                "start": recovery,
                "end": self.ts(-5, 11),
                "failure_state": "",
            },
        ])

        self.assertEqual(result["problem_events"], 0)
        self.assertEqual(result["recovery_events"], 1)
        self.assertEqual(result["days"][0]["failures"], 0)
        self.assertEqual(result["days"][0]["carried_failures"], 1)
        self.assertEqual(result["days"][1]["recoveries"], 1)

    def test_problem_equipment_and_vehicles_are_unique_per_day(self):
        result = self.build([
            {
                "itemid": "104",
                "vehicle_id": "1050",
                "status": "problem",
                "start": self.ts(0, 8),
                "end": self.ts(0, 9),
                "failure_state": "recovered",
            },
            {
                "itemid": "104",
                "vehicle_id": "1050",
                "status": "problem",
                "start": self.ts(0, 10),
                "end": self.ts(0, 11),
                "failure_state": "recovered",
            },
            {
                "itemid": "105",
                "vehicle_id": "1050",
                "status": "problem",
                "start": self.ts(0, 11),
                "end": self.ts(0, 12),
                "failure_state": "recovered",
            },
        ])

        day = result["days"][-1]
        self.assertEqual(day["problem_equipment"], 2)
        self.assertEqual(day["problem_vehicles"], 1)

    def test_report_metadata_is_preserved(self):
        result = self.build(
            [],
            vehicle_options=[{"value": "1050"}],
            truncated=True,
        )

        self.assertEqual(result["vehicle_count"], 1)
        self.assertEqual(result["item_count"], 0)
        self.assertTrue(result["truncated"])
        self.assertEqual(result["generated_at"], self.now)


    def test_service_requests_last_seven_days_and_aggregates(self):
        service = ReportService(
            host_repository=None,
            report_repository=None,
            clock=lambda: self.now,
        )
        report_mock = Mock(return_value={
            "rows": [],
            "vehicle_options": [{"value": "1050"}],
            "truncated": False,
        })
        service.health_report.get_failure_trend_report = report_mock

        result = service.get_failure_trend()

        expected_from = int(datetime.combine(
            self.today - timedelta(days=6),
            datetime.min.time(),
        ).timestamp())

        report_mock.assert_called_once_with(expected_from, self.now)
        self.assertEqual(len(result["days"]), 7)
        self.assertEqual(result["vehicle_count"], 1)
        self.assertEqual(result["generated_at"], self.now)



    def test_events_outside_seven_day_window_are_not_counted_as_daily_events(self):
        result = self.build([
            {
                "itemid": "outside-1",
                "vehicle_id": "1050",
                "status": "problem",
                "start": self.ts(-7, 8),
                "end": self.ts(-7, 10),
                "failure_state": "recovered",
            },
            {
                "itemid": "outside-1",
                "vehicle_id": "1050",
                "status": "healthy",
                "start": self.ts(-7, 10),
                "end": self.ts(-7, 11),
                "failure_state": "",
            },
        ])

        self.assertEqual(result["problem_events"], 0)
        self.assertEqual(result["recovery_events"], 0)
        self.assertEqual(result["long_failures"], 1)
        self.assertEqual(result["long_recoveries"], 1)
        self.assertTrue(all(day["failures"] == 0 for day in result["days"]))
        self.assertTrue(all(day["recoveries"] == 0 for day in result["days"]))

    def test_rows_without_item_id_are_excluded(self):
        result = self.build([
            {
                "itemid": "",
                "vehicle_id": "1050",
                "status": "problem",
                "start": self.ts(0, 8),
                "end": self.ts(0, 10),
                "failure_state": "ongoing",
            },
            {
                "vehicle_id": "1050",
                "status": "problem",
                "start": self.ts(0, 8),
                "end": self.ts(0, 10),
                "failure_state": "ongoing",
            },
        ])

        self.assertEqual(result["item_count"], 0)
        self.assertEqual(result["problem_events"], 0)
        self.assertEqual(result["open_problems"], 0)
        self.assertEqual(result["days"][-1]["problem_equipment"], 0)


    def test_failure_trend_cache_is_reused(self):
        service = ReportService(None, None, clock=lambda: self.now)
        report_mock = Mock(return_value={
            "rows": [],
            "vehicle_options": [],
            "truncated": False,
        })
        service.health_report.get_failure_trend_report = report_mock

        first = service.get_failure_trend()
        second = service.get_failure_trend()

        report_mock.assert_called_once()
        self.assertEqual(first, second)

    def test_failure_trend_cache_expires_after_sixty_seconds(self):
        service = ReportService(None, None, clock=lambda: self.now)
        report_mock = Mock(return_value={
            "rows": [],
            "vehicle_options": [],
            "truncated": False,
        })
        service.health_report.get_failure_trend_report = report_mock

        cache_time = [100.0]
        service._failure_trend_cache.clock = lambda: cache_time[0]

        service.get_failure_trend()
        cache_time[0] = 161.0
        service.get_failure_trend()

        self.assertEqual(report_mock.call_count, 2)

    def test_concurrent_failure_trend_requests_compute_once(self):
        service = ReportService(None, None, clock=lambda: self.now)
        report_mock = Mock(side_effect=lambda start, end: (
            time.sleep(0.05) or {
                "rows": [],
                "vehicle_options": [],
                "truncated": False,
            }
        ))
        service.health_report.get_failure_trend_report = report_mock

        with ThreadPoolExecutor(max_workers=6) as executor:
            results = list(executor.map(
                lambda _: service.get_failure_trend(),
                range(6),
            ))

        report_mock.assert_called_once()
        self.assertTrue(all(result == results[0] for result in results))


if __name__ == "__main__":
    unittest.main()
