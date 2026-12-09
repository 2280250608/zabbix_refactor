# -*- coding: utf-8 -*-

import unittest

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

    def get_items_history_for_range(self, items, start, end):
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


if __name__ == "__main__":
    unittest.main()
