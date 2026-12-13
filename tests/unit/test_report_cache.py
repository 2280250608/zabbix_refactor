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

    def test_total_row_limit_evicts_oldest_entry(self):
        cache = TTLReportCache(max_rows=5)
        cache.set("a", {"rows": [1, 2, 3]})
        cache.set("b", {"rows": [4, 5, 6]})

        self.assertIsNone(cache.get("a"))
        self.assertEqual(cache.get("b")["rows"], [4, 5, 6])

    def test_entry_over_row_limit_is_not_cached(self):
        cache = TTLReportCache(max_rows=2)
        cache.set("large", {"rows": [1, 2, 3]})

        self.assertIsNone(cache.get("large"))

    def test_clear_removes_all_entries(self):
        cache = TTLReportCache()
        cache.set("a", 1)
        cache.clear()

        self.assertIsNone(cache.get("a"))


if __name__ == "__main__":
    unittest.main()
