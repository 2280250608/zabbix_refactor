# -*- coding: utf-8 -*-

import unittest

from application.reports.report_cache import TTLReportCache


class TTLReportCacheTests(unittest.TestCase):

    def test_expired_entry_is_not_returned(self):
        now = [100]
        cache = TTLReportCache(ttl_seconds=5, clock=lambda: now[0])
        cache.set("a", {"rows": [1]})

        now[0] = 105

        self.assertIsNone(cache.get("a"))

    def test_lru_entry_is_evicted_when_entry_limit_is_reached(self):
        cache = TTLReportCache(max_entries=2)
        cache.set("a", 1)
        cache.set("b", 2)
        self.assertEqual(cache.get("a"), 1)
        cache.set("c", 3)

        self.assertIsNone(cache.get("b"))
        self.assertEqual(cache.get("a"), 1)
        self.assertEqual(cache.get("c"), 3)

    def test_get_returns_isolated_data(self):
        cache = TTLReportCache()
        cache.set("a", {"rows": [{"value": 1}]})

        result = cache.get("a")
        result["rows"][0]["value"] = 9

        self.assertEqual(cache.get("a")["rows"][0]["value"], 1)

    def test_get_page_returns_only_requested_rows(self):
        cache = TTLReportCache()
        cache.set("report", {
            "rows": [{"id": i} for i in range(5)],
            "summary": {"status": "ok"},
            "pagination": {"page": 1},
        })

        result = cache.get_page("report", 2, 2)

        self.assertEqual(result["rows"], [{"id": 2}, {"id": 3}])
        self.assertEqual(result["summary"], {"status": "ok"})
        self.assertEqual(result["pagination"], {
            "page": 2,
            "page_size": 2,
            "total": 5,
            "total_pages": 3,
        })

    def test_get_page_returns_isolated_data(self):
        cache = TTLReportCache()
        cache.set("report", {
            "rows": [{"id": 1}],
            "summary": {"status": "ok"},
        })

        result = cache.get_page("report", 1, 10)
        result["rows"][0]["id"] = 99
        result["summary"]["status"] = "changed"

        cached = cache.get_page("report", 1, 10)
        self.assertEqual(cached["rows"], [{"id": 1}])
        self.assertEqual(cached["summary"], {"status": "ok"})

    def test_row_limit_is_independent_for_each_report(self):
        cache = TTLReportCache(max_entries=8, max_rows=5)
        cache.set("a", {"rows": [1, 2, 3]})
        cache.set("b", {"rows": [4, 5, 6]})

        self.assertEqual(cache.get("a")["rows"], [1, 2, 3])
        self.assertEqual(cache.get("b")["rows"], [4, 5, 6])

    def test_entry_over_row_limit_is_not_cached(self):
        cache = TTLReportCache(max_rows=2)
        cache.set("large", {"rows": [1, 2, 3]})

        self.assertIsNone(cache.get("large"))

    def test_large_report_with_49200_rows_is_cached_and_paginated(self):
        cache = TTLReportCache(
            ttl_seconds=60,
            max_entries=8,
            max_rows=60000,
        )
        rows = [{"id": i} for i in range(49200)]

        cache.set("large-report", {"rows": rows})

        result = cache.get_page("large-report", 4920, 10)

        self.assertIsNotNone(result)
        self.assertEqual(len(result["rows"]), 10)
        self.assertEqual(result["rows"][0], {"id": 49190})
        self.assertEqual(result["pagination"]["total"], 49200)
        self.assertEqual(result["pagination"]["page"], 4920)

    def test_window_page_uses_global_total_and_local_offset(self):
        cache = TTLReportCache(max_rows=60)
        cache.set("window", {
            "rows": [{"id": i} for i in range(100, 160)],
            "window_start": 100,
            "total": 250,
            "summary": {"status": "ok"},
        })

        result = cache.get_page("window", 12, 10)

        self.assertIsNotNone(result)
        self.assertEqual(
            result["rows"],
            [{"id": i} for i in range(110, 120)],
        )
        self.assertEqual(result["pagination"], {
            "page": 12,
            "page_size": 10,
            "total": 250,
            "total_pages": 25,
        })
        self.assertEqual(result["summary"], {"status": "ok"})

    def test_page_outside_cached_window_is_a_cache_miss(self):
        cache = TTLReportCache(max_rows=60)
        cache.set("window", {
            "rows": [{"id": i} for i in range(100, 160)],
            "window_start": 100,
            "total": 250,
        })

        self.assertIsNone(cache.get_page("window", 10, 10))
        self.assertIsNone(cache.get_page("window", 17, 10))

    def test_last_partial_page_is_returned_from_cached_window(self):
        cache = TTLReportCache(max_rows=10)
        cache.set("window", {
            "rows": [{"id": i} for i in range(20, 25)],
            "window_start": 20,
            "total": 25,
        })

        result = cache.get_page("window", 3, 10)

        self.assertIsNotNone(result)
        self.assertEqual(
            result["rows"],
            [{"id": i} for i in range(20, 25)],
        )
        self.assertEqual(result["pagination"], {
            "page": 3,
            "page_size": 10,
            "total": 25,
            "total_pages": 3,
        })

    def test_clear_removes_all_entries(self):
        cache = TTLReportCache()
        cache.set("a", 1)
        cache.clear()

        self.assertIsNone(cache.get("a"))


if __name__ == "__main__":
    unittest.main()
