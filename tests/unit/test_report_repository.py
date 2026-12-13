# -*- coding: utf-8 -*-
"""
مسئولیت: آزمون Repository گزارش‌های Zabbix.
محدودیت: تمام پاسخ‌ها ساختگی هستند و هیچ ارتباط واقعی برقرار نمی‌شود.
"""

import unittest

from infrastructure.zabbix.repositories.report_repository import (
    ReportRepository,
)


class FakeClient:
    def __init__(self, responses=None):
        self.responses = list(responses or [])
        self.calls = []

    def api_call(self, method, params):
        self.calls.append((method, params))

        if not self.responses:
            return []

        expected_method, response = self.responses.pop(0)
        if method != expected_method:
            raise AssertionError(
                "Expected %s, received %s" % (expected_method, method)
            )

        return response


class ReportRepositoryTests(unittest.TestCase):

    def test_get_report_items_uses_active_items(self):
        client = FakeClient([
            ("item.get", [{"itemid": "10", "hostid": "100"}])
        ])
        repository = ReportRepository(client=client)

        result = repository.get_report_items(["100", "101"])

        self.assertEqual(result[0]["itemid"], "10")
        self.assertEqual(client.calls[0][1]["hostids"], ["100", "101"])
        self.assertEqual(client.calls[0][1]["filter"], {"status": 0})

    def test_get_history_rejects_non_numeric_type(self):
        repository = ReportRepository(client=FakeClient())

        with self.assertRaises(ValueError):
            repository.get_history(
                ["10"], 1, 100, 200
            )

    def test_get_items_history_preserves_baseline_and_samples(self):
        client = FakeClient([
            ("history.get", [
                {"itemid": "10", "clock": "90", "value": "1"},
                {"itemid": "10", "clock": "95", "value": "0"},
            ]),
            ("history.get", [
                {"itemid": "10", "clock": "110", "value": "0"},
                {"itemid": "10", "clock": "120", "value": "1"},
            ]),
        ])
        repository = ReportRepository(client=client)

        baseline, records, items, truncated = (
            repository.get_items_history(
                [{"itemid": "10", "value_type": "3"}],
                100,
                200,
            )
        )

        self.assertEqual(baseline["10"], (95, "0"))
        self.assertEqual(
            records["10"],
            [(110, "0"), (120, "1")],
        )
        self.assertIn("10", items)
        self.assertFalse(truncated)

    def test_get_items_history_marks_saturated_range_without_splitting(self):
        client = FakeClient([
            ("history.get", []),
            ("history.get", [
                {"itemid": "10", "clock": "110", "value": "0"},
                {"itemid": "10", "clock": "120", "value": "1"},
            ]),
        ])
        repository = ReportRepository(client=client)
        repository.DATA_LIMIT = 2

        baseline, records, items, truncated = (
            repository.get_items_history(
                [{"itemid": "10", "value_type": "3"}],
                100,
                200,
            )
        )

        self.assertTrue(truncated)
        self.assertEqual(records["10"], [(110, "0"), (120, "1")])
        self.assertEqual(len(client.calls), 2)
        self.assertEqual(client.calls[1][1]["time_from"], 100)
        self.assertEqual(client.calls[1][1]["time_till"], 200)
        self.assertEqual(client.calls[1][1]["sortorder"], "ASC")
        self.assertEqual(client.calls[1][1]["limit"], 2)


    def test_latest_history_before_groups_items_and_expands_for_missing_baseline(self):
        client = FakeClient([
            ("history.get", [
                {"itemid": "10", "clock": "95", "value": "1"},
            ]),
            ("history.get", [
                {"itemid": "11", "clock": "50", "value": "0"},
            ]),
        ])
        repository = ReportRepository(client=client)

        result, truncated = repository.get_latest_history_before([
            {"itemid": "10", "value_type": "3"},
            {"itemid": "11", "value_type": "3"},
        ], end=100, initial_window=10)

        self.assertEqual(result["10"], (95, "1"))
        self.assertEqual(result["11"], (50, "0"))
        self.assertFalse(truncated)
        self.assertEqual(len(client.calls), 2)
        self.assertEqual(client.calls[0][1]["itemids"], ["10", "11"])
        self.assertEqual(client.calls[0][1]["time_from"], 90)
        self.assertEqual(client.calls[0][1]["time_till"], 99)
        self.assertEqual(client.calls[1][1]["itemids"], ["11"])
        self.assertEqual(client.calls[1][1]["time_from"], 70)
        self.assertEqual(client.calls[1][1]["time_till"], 89)

    def test_items_history_for_range_uses_independent_baselines(self):
        client = FakeClient([
            ("history.get", [
                {"itemid": "10", "clock": "90", "value": "0"},
                {"itemid": "11", "clock": "95", "value": "1"},
                {"itemid": "10", "clock": "110", "value": "0"},
                {"itemid": "11", "clock": "120", "value": "1"},
            ]),
        ])
        repository = ReportRepository(client=client)

        baseline, records, items, truncated = (
            repository.get_items_history_for_range(
                [
                    {"itemid": "10", "value_type": "3"},
                    {"itemid": "11", "value_type": "3"},
                ],
                100,
                200,
                baseline_window=180,
            )
        )

        self.assertEqual(baseline["10"], (90, "0"))
        self.assertEqual(baseline["11"], (95, "1"))
        self.assertEqual(records["10"], [(110, "0")])
        self.assertEqual(records["11"], [(120, "1")])
        self.assertEqual(set(items), {"10", "11"})
        self.assertFalse(truncated)

        self.assertEqual(len(client.calls), 1)
        self.assertEqual(client.calls[0][1]["itemids"], ["10", "11"])
        self.assertEqual(client.calls[0][1]["time_from"], 0)
        self.assertEqual(client.calls[0][1]["time_till"], 200)


    def test_items_history_for_range_groups_unbounded_baselines(self):
        client = FakeClient([
            ("history.get", [
                {"itemid": "10", "clock": "900", "value": "0"},
                {"itemid": "11", "clock": "950", "value": "1"},
            ]),
            ("history.get", [
                {"itemid": "10", "clock": "1100", "value": "1"},
                {"itemid": "11", "clock": "1150", "value": "0"},
            ]),
        ])
        repository = ReportRepository(client=client)

        baseline, records, items, truncated = (
            repository.get_items_history_for_range(
                [
                    {"itemid": "10", "value_type": "3"},
                    {"itemid": "11", "value_type": "3"},
                ],
                1000,
                1200,
            )
        )

        self.assertEqual(baseline["10"], (900, "0"))
        self.assertEqual(baseline["11"], (950, "1"))
        self.assertEqual(records["10"], [(1100, "1")])
        self.assertEqual(records["11"], [(1150, "0")])
        self.assertEqual(set(items), {"10", "11"})
        self.assertFalse(truncated)

        # یک درخواست گروهی برای Baseline و یک درخواست برای بازه اصلی.
        self.assertEqual(len(client.calls), 2)
        self.assertEqual(client.calls[0][1]["itemids"], ["10", "11"])
        self.assertEqual(client.calls[0][1]["time_till"], 999)
        self.assertEqual(client.calls[1][1]["time_from"], 1000)

    def test_windowed_history_removes_only_exact_duplicates(self):
        client = FakeClient([
            ("history.get", [
                {"itemid": "10", "clock": "110", "value": "0"},
                {"itemid": "10", "clock": "110", "value": "0"},
                {"itemid": "10", "clock": "110", "value": "1"},
            ])
        ])
        repository = ReportRepository(client=client)

        records, truncated = repository.get_history_windowed(
            ["10"], 3, 110, 110, limit=10
        )

        self.assertEqual(len(records), 2)
        self.assertEqual(
            {record["value"] for record in records},
            {"0", "1"},
        )
        self.assertFalse(truncated)

    def test_saturated_window_is_split(self):
        client = FakeClient([
            ("history.get", [
                {"itemid": "10", "clock": "100", "value": "0"},
                {"itemid": "10", "clock": "101", "value": "1"},
            ]),
            ("history.get", [
                {"itemid": "10", "clock": "100", "value": "0"},
            ]),
            ("history.get", [
                {"itemid": "10", "clock": "101", "value": "1"},
            ]),
        ])
        repository = ReportRepository(client=client)

        records, truncated = repository.get_history_windowed(
            ["10"], 3, 100, 101, window_seconds=2, limit=2
        )

        self.assertEqual(len(records), 2)
        self.assertFalse(truncated)
        self.assertEqual(len(client.calls), 3)




    def test_history_from_first_record_groups_history_types(self):
        client = FakeClient([
            ("history.get", [{"itemid": "10", "clock": "100", "value": "0"}]),
            ("history.get", [
                {"itemid": "10", "clock": "100", "value": "0"},
                {"itemid": "10", "clock": "110", "value": "1"},
            ]),
            ("history.get", [{"itemid": "11", "clock": "105", "value": "1"}]),
            ("history.get", [
                {"itemid": "11", "clock": "105", "value": "1"},
                {"itemid": "11", "clock": "115", "value": "0"},
            ]),
        ])
        repository = ReportRepository(client=client)

        records, items, truncated = repository.get_items_history_from_first([
            {"itemid": "10", "value_type": "3"},
            {"itemid": "11", "value_type": "0"},
        ], 200)

        self.assertEqual(records["10"], [(100, "0"), (110, "1")])
        self.assertEqual(records["11"], [(105, "1"), (115, "0")])
        self.assertEqual(set(items), {"10", "11"})
        self.assertFalse(truncated)
        self.assertEqual(len(client.calls), 4)
        self.assertEqual(client.calls[0][1]["limit"], 1)
        self.assertEqual(client.calls[1][1]["time_from"], 100)
        self.assertEqual(client.calls[1][1]["time_till"], 200)

    def test_history_from_first_record_returns_empty_without_history(self):
        client = FakeClient([("history.get", [])])
        repository = ReportRepository(client=client)

        records, items, truncated = repository.get_items_history_from_first([
            {"itemid": "10", "value_type": "3"},
        ], 200)

        self.assertEqual(records, {"10": []})
        self.assertIn("10", items)
        self.assertFalse(truncated)
        self.assertEqual(len(client.calls), 1)

    def test_history_from_first_record_splits_saturated_range(self):
        client = FakeClient([
            ("history.get", [{"itemid": "10", "clock": "100", "value": "0"}]),
            ("history.get", [
                {"itemid": "10", "clock": "100", "value": "0"},
                {"itemid": "10", "clock": "101", "value": "1"},
            ]),
            ("history.get", [{"itemid": "10", "clock": "100", "value": "0"}]),
            ("history.get", [{"itemid": "10", "clock": "101", "value": "1"}]),
        ])
        repository = ReportRepository(client=client)
        repository.FIRST_HISTORY_LIMIT = 2

        records, items, truncated = repository.get_items_history_from_first([
            {"itemid": "10", "value_type": "3"},
        ], 101)

        self.assertEqual(records["10"], [(100, "0"), (101, "1")])
        self.assertFalse(truncated)
        self.assertEqual(len(client.calls), 4)


if __name__ == "__main__":
    unittest.main()
