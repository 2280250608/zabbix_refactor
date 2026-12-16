# -*- coding: utf-8 -*-

import unittest
from unittest.mock import patch

from application.reports.health_report import HealthReportService


class FakeHostRepository:
    def __init__(self, hosts):
        self.hosts = hosts

    def get_hosts_by_group(self):
        return list(self.hosts)


class FakeReportRepository:
    def __init__(self, items=None, records=None, truncated=False, baselines=None):
        self.items = items or []
        self.records = records or {}
        self.truncated = truncated
        self.baselines = baselines or {}
        self.requested_range = None
        self.requested_host_ids = None
        self.history_item_ids = None
        self.history_requests = 0

    def get_report_items(self, host_ids):
        self.requested_host_ids = list(host_ids)
        return [
            item for item in self.items
            if str(item["hostid"]) in self.requested_host_ids
        ]

    def get_items_history_from_first(self, items, end):
        item_ids = {str(item["itemid"]) for item in items}
        self.history_item_ids = item_ids
        records = {
            item_id: self.records.get(item_id, [])
            for item_id in item_ids
        }
        return records, {}, self.truncated

    def get_recent_baselines(self, items, start, window_seconds=180):
        self.history_requests += 1
        item_ids = {str(item["itemid"]) for item in items}
        self.history_item_ids = item_ids
        return (
            {
                item_id: self.baselines[item_id]
                for item_id in item_ids if item_id in self.baselines
            },
            False,
        )

    def iter_history_chunks(
        self, item_ids, history_type, start, end,
        window_seconds=None, limit=None,
    ):
        records = []
        for item_id in item_ids:
            for record in self.records.get(str(item_id), []):
                if isinstance(record, dict):
                    clock = int(record["clock"])
                    value = record["value"]
                else:
                    clock, value = record
                    clock = int(clock)

                if start <= clock < end:
                    records.append({
                        "itemid": str(item_id),
                        "clock": clock,
                        "value": str(value),
                    })

        records.sort(key=lambda row: (
            row["clock"], row["itemid"], row["value"]
        ))
        yield {
            "records": records,
            "truncated": self.truncated,
        }

    def get_items_history_for_range(self, items, start, end, baseline_window=None):
        self.history_requests += 1
        item_ids = {str(item["itemid"]) for item in items}
        self.history_item_ids = item_ids
        self.requested_range = (start, end)
        records = {
            item_id: self.records.get(item_id, [])
            for item_id in item_ids
        }
        baselines = {
            item_id: self.baselines[item_id]
            for item_id in item_ids if item_id in self.baselines
        }
        item_map = {str(item["itemid"]): item for item in items}
        return baselines, records, item_map, self.truncated


class HealthReportTests(unittest.TestCase):

    def setUp(self):
        self.hosts = [
            {"hostid": "1", "host": "1050", "name": "Vehicle 1050"},
            {"hostid": "2", "host": "1051", "name": "Vehicle 1051"},
        ]

    def build_service(self, items=None, records=None, truncated=False,
                      hosts=None, now=1000, baselines=None):
        host_repository = FakeHostRepository(
            self.hosts if hosts is None else hosts
        )
        report_repository = FakeReportRepository(
            items=items,
            records=records,
            truncated=truncated,
            baselines=baselines,
        )
        service = HealthReportService(
            host_repository,
            report_repository,
            clock=lambda: now,
        )
        return service, report_repository

    def test_empty_host_group_returns_empty_report(self):
        service, _ = self.build_service(hosts=[])

        result = service.get_status_segment_report()

        self.assertEqual(result["mode"], "status_segments")
        self.assertEqual(result["rows"], [])
        self.assertEqual(result["vehicle_options"], [])
        self.assertNotIn("range", result)

    def test_vehicle_options_include_hosts_before_vehicle_filter(self):
        service, repository = self.build_service()

        result = service.get_status_segment_report({
            "vehicle_id": "1051",
        })

        self.assertEqual(repository.requested_host_ids, ["2"])
        self.assertEqual(
            result["vehicle_options"],
            [
                {"id": "1050", "name": "Vehicle 1050"},
                {"id": "1051", "name": "Vehicle 1051"},
            ],
        )

    def test_item_without_history_returns_unknown_row(self):
        items = [{
            "itemid": "10",
            "hostid": "1",
            "name": "Mikrotik: SNMP agent availability",
            "value_type": "3",
        }]
        service, _ = self.build_service(items=items)

        result = service.get_status_segment_report()

        self.assertEqual(len(result["rows"]), 1)
        row = result["rows"][0]
        self.assertEqual(row["itemid"], "10")
        self.assertEqual(row["status"], "unknown")
        self.assertIsNone(row["start"])
        self.assertIsNone(row["duration_seconds"])
        self.assertIn("هیچ رکوردی", row["description"])

    def test_ping_requires_three_samples_to_confirm_status(self):
        items = [{
            "itemid": "20",
            "hostid": "1",
            "name": "Camera 1: ICMP ping",
            "value_type": "3",
        }]
        records = {
            "20": [
                (900, "1"),
                (910, "1"),
                (920, "1"),
            ]
        }
        service, _ = self.build_service(
            items=items,
            records=records,
        )

        result = service.get_status_segment_report()

        self.assertEqual(len(result["rows"]), 1)
        row = result["rows"][0]
        self.assertEqual(row["status"], "healthy")
        self.assertEqual(row["start"], 900)
        self.assertEqual(row["end"], 1000)

    def test_status_filter_excludes_non_matching_rows(self):
        items = [{
            "itemid": "30",
            "hostid": "1",
            "name": "Mikrotik: SNMP agent availability",
            "value_type": "3",
        }]
        records = {
            "30": [
                (900, "1"),
            ]
        }
        service, _ = self.build_service(
            items=items,
            records=records,
        )

        result = service.get_status_segment_report({
            "status": "problem",
        })

        self.assertEqual(result["rows"], [])

    def test_equipment_filter_is_applied_before_history_request(self):
        items = [
            {
                "itemid": "40",
                "hostid": "1",
                "name": "Mikrotik: SNMP agent availability",
                "value_type": "3",
            },
            {
                "itemid": "41",
                "hostid": "1",
                "name": "NVR: ICMP ping",
                "value_type": "3",
            },
        ]
        service, repository = self.build_service(items=items)

        service.get_status_segment_report({
            "equipment": "nvr",
        })

        self.assertEqual(
            repository.requested_host_ids,
            ["1", "2"],
        )
        self.assertEqual(repository.history_item_ids, {"41"})

    def test_failure_trend_report_uses_range_history_and_baseline(self):
        items = [{
            "itemid": "60",
            "hostid": "1",
            "name": "Mikrotik: SNMP agent availability",
            "value_type": "3",
        }]
        service, repository = self.build_service(
            items=items,
            baselines={"60": (950, "0")},
            records={"60": [(1050, "1")]},
            now=1200,
        )

        result = service.get_failure_trend_report(1000, 1200)

        self.assertEqual(repository.requested_range, (1000, 1200))
        self.assertEqual(
            [(r["start"], r["end"], r["status"]) for r in result["rows"]],
            [(1000, 1050, "problem"), (1050, 1200, "healthy")],
        )
        self.assertTrue(result["rows"][0]["carried_from_before"])
        self.assertFalse(result["rows"][0]["initial_failure"])

    def test_failure_trend_report_keeps_unknown_for_stale_baseline(self):
        items = [{
            "itemid": "61",
            "hostid": "1",
            "name": "Mikrotik: SNMP agent availability",
            "value_type": "3",
        }]
        service, _ = self.build_service(
            items=items,
            baselines={"61": (100, "0")},
            records={},
            now=1200,
        )

        result = service.get_failure_trend_report(1000, 1200)

        self.assertEqual(len(result["rows"]), 1)
        self.assertEqual(result["rows"][0]["status"], "unknown")

    def test_router_loss_report_threshold_boundaries(self):
        cases = (
            ("0", "healthy"),
            ("2", "healthy"),
            ("2.01", "unstable"),
            ("98", "unstable"),
            ("98.01", "disconnected"),
            ("100", "disconnected"),
        )

        for value, expected in cases:
            with self.subTest(loss=value):
                items = [{
                    "itemid": "70",
                    "hostid": "1",
                    "name": "Mikrotik: ICMP loss",
                    "value_type": "0",
                }]
                service, _ = self.build_service(
                    items=items,
                    records={"70": [(900, value)]},
                )

                result = service.get_status_segment_report()
                self.assertEqual(len(result["rows"]), 1)
                self.assertEqual(result["rows"][0]["status"], expected)

    def test_router_loss_invalid_history_is_monitoring_error(self):
        items = [{
            "itemid": "71",
            "hostid": "1",
            "name": "Mikrotik: ICMP loss",
            "value_type": "0",
        }]
        service, _ = self.build_service(
            items=items,
            records={"71": [(900, "invalid")]},
        )

        result = service.get_status_segment_report()

        self.assertEqual(result["rows"][0]["status"], "monitoring_error")
        self.assertIn("خطای پایش", result["rows"][0]["status_label"])

    def test_stale_router_loss_history_becomes_monitoring_error(self):
        items = [{
            "itemid": "72",
            "hostid": "1",
            "name": "Mikrotik: ICMP loss",
            "value_type": "0",
        }]
        service, _ = self.build_service(
            items=items,
            records={"72": [(700, "0")]},
        )

        result = service.get_status_segment_report()

        self.assertTrue(
            any(row["status"] == "monitoring_error" for row in result["rows"])
        )

    def test_nvr_ping_remains_binary(self):
        items = [{
            "itemid": "73",
            "hostid": "1",
            "name": "NVR: ICMP ping",
            "value_type": "3",
        }]
        service, _ = self.build_service(
            items=items,
            records={"73": [(900, "0")]},
        )

        result = service.get_status_segment_report()

        self.assertEqual(result["rows"][0]["status"], "problem")
        self.assertNotIn(
            result["rows"][0]["status"],
            ("unstable", "disconnected", "monitoring_error"),
        )

    def test_failure_trend_router_loss_transitions_do_not_create_recovery(self):
        items = [{
            "itemid": "74",
            "hostid": "1",
            "name": "Mikrotik: ICMP loss",
            "value_type": "0",
        }]
        service, _ = self.build_service(
            items=items,
            baselines={"74": (990, "0")},
            records={"74": [
                (1010, "10"),
                (1020, "100"),
                (1030, "0"),
            ]},
            now=1100,
        )

        result = service.get_failure_trend_report(1000, 1100)

        self.assertEqual(
            [(row["start"], row["end"], row["status"])
             for row in result["rows"]],
            [
                (1000, 1010, "healthy"),
                (1010, 1020, "unstable"),
                (1020, 1030, "disconnected"),
                (1030, 1100, "healthy"),
            ],
        )
        self.assertTrue(all(
            row["failure_state"] != "recovered"
            for row in result["rows"]
        ))

    def test_failure_trend_invalid_router_loss_is_monitoring_error(self):
        items = [{
            "itemid": "75",
            "hostid": "1",
            "name": "Mikrotik: ICMP loss",
            "value_type": "0",
        }]
        service, _ = self.build_service(
            items=items,
            baselines={"75": (990, "0")},
            records={"75": [(1010, "invalid")]},
            now=1100,
        )

        result = service.get_failure_trend_report(1000, 1100)

        self.assertTrue(any(
            row["status"] == "monitoring_error"
            for row in result["rows"]
        ))
        self.assertTrue(all(
            row["failure_state"] != "recovered"
            for row in result["rows"]
        ))

    def test_failure_trend_stale_router_loss_becomes_monitoring_error(self):
        items = [{
            "itemid": "76",
            "hostid": "1",
            "name": "Mikrotik: ICMP loss",
            "value_type": "0",
        }]
        service, _ = self.build_service(
            items=items,
            baselines={"76": (800, "0")},
            records={},
            now=1100,
        )

        result = service.get_failure_trend_report(1000, 1100)

        self.assertTrue(any(
            row["status"] == "monitoring_error"
            for row in result["rows"]
        ))

    def test_truncated_history_flag_is_preserved(self):
        items = [{
            "itemid": "50",
            "hostid": "1",
            "name": "Mikrotik: SNMP agent availability",
            "value_type": "3",
        }]
        service, _ = self.build_service(
            items=items,
            truncated=True,
        )

        result = service.get_status_segment_report()

        self.assertTrue(result["truncated"])


    def test_status_report_paginates_in_descending_order(self):
        items = [
            {
                "itemid": str(item_id),
                "hostid": "1",
                "name": "Mikrotik: SNMP agent availability",
                "value_type": "3",
            }
            for item_id in (80, 81, 82)
        ]
        records = {
            "80": [(800, "1")],
            "81": [(850, "1")],
            "82": [(900, "1")],
        }
        service, _ = self.build_service(items=items, records=records)

        full = service.get_status_segment_report({"page_size": 10})
        first = service.get_status_segment_report({
            "page": 1, "page_size": 2,
        })
        second = service.get_status_segment_report({
            "page": 2, "page_size": 2,
        })

        expected_total = len(full["rows"])
        expected_pages = max(1, (expected_total + 1) // 2)

        self.assertEqual(full["pagination"]["total"], expected_total)
        self.assertEqual(first["pagination"]["total"], expected_total)
        self.assertEqual(second["pagination"]["total"], expected_total)
        self.assertEqual(first["pagination"]["total_pages"], expected_pages)
        self.assertEqual(second["pagination"]["total_pages"], expected_pages)
        self.assertEqual(first["pagination"]["page"], 1)
        self.assertEqual(second["pagination"]["page"], 2)

        full_ids = [row["itemid"] for row in full["rows"]]
        paged_ids = [
            row["itemid"] for row in first["rows"] + second["rows"]
        ]
        self.assertEqual(paged_ids, full_ids)
        full_keys = [
            (row["itemid"], row["start"], row["end"], row["status"])
            for row in full["rows"]
        ]
        paged_keys = [
            (row["itemid"], row["start"], row["end"], row["status"])
            for row in first["rows"] + second["rows"]
        ]
        self.assertEqual(len(paged_keys), len(set(paged_keys)))
        self.assertEqual(paged_keys, full_keys)
        self.assertEqual(
            [row["start"] for row in full["rows"]],
            sorted(
                [row["start"] for row in full["rows"]],
                reverse=True,
            ),
        )

    def test_status_report_pages_reuse_cached_history(self):
        items = [
            {
                "itemid": str(item_id),
                "hostid": "1",
                "name": "Mikrotik: SNMP agent availability",
                "value_type": "3",
            }
            for item_id in (91, 92, 93)
        ]
        records = {
            "91": [(800, "1")],
            "92": [(850, "1")],
            "93": [(900, "1")],
        }
        service, repository = self.build_service(
            items=items,
            records=records,
        )

        first = service.get_status_segment_report({
            "page": 1,
            "page_size": 1,
        })
        second = service.get_status_segment_report({
            "page": 2,
            "page_size": 1,
        })

        self.assertEqual(repository.history_requests, 1)
        self.assertGreaterEqual(first["pagination"]["total"], 2)
        self.assertEqual(
            first["pagination"]["total"],
            second["pagination"]["total"],
        )
        self.assertEqual(first["pagination"]["page"], 1)
        self.assertEqual(second["pagination"]["page"], 2)
        self.assertNotEqual(
            first["rows"][0]["itemid"],
            second["rows"][0]["itemid"],
        )

    def test_status_report_pagination_preserves_status_filter(self):
        items = [
            {
                "itemid": str(item_id),
                "hostid": "1",
                "name": "Mikrotik: SNMP agent availability",
                "value_type": "3",
            }
            for item_id in (83, 84, 85)
        ]
        records = {
            "83": [(800, "1")],
            "84": [(850, "0")],
            "85": [(900, "1")],
        }
        service, _ = self.build_service(items=items, records=records)

        result = service.get_status_segment_report({
            "status": "healthy",
            "page": 1,
            "page_size": 1,
        })

        self.assertEqual(result["pagination"]["total"], 2)
        self.assertEqual(result["pagination"]["total_pages"], 2)
        self.assertEqual(len(result["rows"]), 1)
        self.assertTrue(all(
            row["status"] == "healthy" for row in result["rows"]
        ))

    def test_empty_status_report_clamps_large_page_to_first_page(self):
        service, _ = self.build_service(items=[])

        result = service.get_status_segment_report({
            "page": 99,
            "page_size": 10,
            "status": "healthy",
        })

        self.assertEqual(result["pagination"]["page"], 1)
        self.assertEqual(result["pagination"]["total"], 0)
        self.assertEqual(result["pagination"]["total_pages"], 1)
        self.assertEqual(result["rows"], [])

    def test_status_report_page_beyond_last_page_is_clamped(self):
        items = [{
            "itemid": "86",
            "hostid": "1",
            "name": "Mikrotik: SNMP agent availability",
            "value_type": "3",
        }]
        service, _ = self.build_service(
            items=items,
            records={"86": [(900, "1")]},
        )

        result = service.get_status_segment_report({
            "page": 99,
            "page_size": 1,
        })

        self.assertEqual(result["pagination"]["page"], 1)
        self.assertEqual(result["pagination"]["total"], 1)
        self.assertEqual(len(result["rows"]), 1)


    def test_status_report_windows_preserve_shift_and_overlap(self):
        items = [{
            "itemid": "86",
            "hostid": "1",
            "name": "Mikrotik: SNMP agent availability",
            "value_type": "3",
        }]

        def build_window(**kwargs):
            offset = kwargs["offset"]
            limit = kwargs["limit"]
            total = 200000
            count = min(limit, max(0, total - offset))
            return (
                [{"id": index} for index in range(offset, offset + count)],
                total,
            )

        cases = (
            (1, 0),
            (5001, 50000),
            (6001, 50000),
            (10001, 100000),
        )

        with patch(
            "application.reports.health_report.build_report_rows",
            side_effect=build_window,
        ) as builder:
            for requested_page, expected_window_start in cases:
                service, _ = self.build_service(items=items)
                result = service.get_status_segment_report({
                    "page": requested_page,
                    "page_size": 10,
                })

                call = builder.call_args
                self.assertEqual(
                    call.kwargs["offset"],
                    expected_window_start,
                )
                self.assertEqual(call.kwargs["limit"], 60000)
                self.assertEqual(
                    result["rows"][0]["id"],
                    (requested_page - 1) * 10,
                )
                self.assertEqual(result["pagination"]["total"], 200000)

    def test_status_report_rebuilds_window_after_large_page_is_clamped(self):
        items = [{
            "itemid": "86",
            "hostid": "1",
            "name": "Mikrotik: SNMP agent availability",
            "value_type": "3",
        }]
        total = 123456

        def build_window(**kwargs):
            offset = kwargs["offset"]
            limit = kwargs["limit"]
            count = min(limit, max(0, total - offset))
            return (
                [{"id": index} for index in range(offset, offset + count)],
                total,
            )

        service, _ = self.build_service(items=items)

        with patch(
            "application.reports.health_report.build_report_rows",
            side_effect=build_window,
        ) as builder:
            result = service.get_status_segment_report({
                "page": 99999,
                "page_size": 10,
            })

        self.assertEqual(
            [call.kwargs["offset"] for call in builder.call_args_list],
            [950000, 100000],
        )
        self.assertEqual(result["pagination"]["page"], 12346)
        self.assertEqual(result["pagination"]["total"], total)
        self.assertEqual(
            result["rows"],
            [{"id": index} for index in range(123450, 123456)],
        )


if __name__ == "__main__":
    unittest.main()
