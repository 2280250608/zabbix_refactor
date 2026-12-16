# -*- coding: utf-8 -*-

import unittest

from application.reports.row_builder import build_report_rows


class ReportRowBuilderTests(unittest.TestCase):
    def build(self, items, intervals):
        return build_report_rows(
            selected_items=items,
            baselines={},
            records_by_item={},
            intervals_by_item=intervals,
            start=0,
            end=1000,
            status_filter=None,
            status_labels={"healthy": "سالم", "problem": "مشکل"},
            is_router_loss_item=lambda item: False,
        )

    def test_existing_builder_orders_rows_descending(self):
        items = [
            {
                "itemid": str(item_id),
                "_equipment": "router",
                "_check_label": "Ping",
                "_vehicle_id": "1050",
                "_vehicle_name": "Vehicle 1050",
                "lastclock": 900,
            }
            for item_id in (1, 2, 3)
        ]
        intervals = {
            "1": [{"start": 100, "end": 200, "status": "healthy"}],
            "2": [{"start": 300, "end": 400, "status": "healthy"}],
            "3": [{"start": 200, "end": 250, "status": "healthy"}],
        }

        rows = self.build(items, intervals)

        self.assertEqual(
            [row["start"] for row in rows],
            [300, 200, 100],
        )
        self.assertTrue(all("_sort" not in row for row in rows))

    def test_window_returns_exact_slice_and_full_total(self):
        items = [
            {
                "itemid": str(item_id),
                "_equipment": "router",
                "_check_label": "Ping",
                "_vehicle_id": "1050",
                "_vehicle_name": "Vehicle 1050",
                "lastclock": 900,
            }
            for item_id in (1, 2, 3)
        ]
        intervals = {
            "1": [{"start": 100, "end": 150, "status": "healthy"}],
            "2": [{"start": 300, "end": 350, "status": "healthy"}],
            "3": [{"start": 200, "end": 250, "status": "healthy"}],
        }

        rows, total = build_report_rows(
            selected_items=items,
            baselines={},
            records_by_item={},
            intervals_by_item=intervals,
            start=0,
            end=1000,
            status_filter=None,
            status_labels={"healthy": "سالم", "problem": "مشکل"},
            is_router_loss_item=lambda item: False,
            offset=1,
            limit=1,
            return_total=True,
        )

        self.assertEqual(total, 3)
        self.assertEqual([row["start"] for row in rows], [200])

    def test_equal_sort_keys_preserve_item_generation_order(self):
        items = [
            {
                "itemid": "10",
                "_equipment": "router",
                "_check_label": "Ping",
                "_vehicle_id": "1050",
                "_vehicle_name": "Vehicle 1050",
                "lastclock": 900,
            }
        ]
        intervals = {
            "10": [
                {"itemid": "10", "start": 100, "end": 200,
                 "status": "healthy", "marker": "first"},
                {"itemid": "10", "start": 100, "end": 200,
                 "status": "healthy", "marker": "second"},
                {"itemid": "10", "start": 100, "end": 200,
                 "status": "healthy", "marker": "third"},
            ]
        }

        rows = self.build(items, intervals)

        self.assertEqual(
            [row["marker"] for row in rows],
            ["first", "second", "third"],
        )

if __name__ == "__main__":
    unittest.main()
