# -*- coding: utf-8 -*-
"""
مسئولیت: آزمون سرویس کاربردی دریافت Uptime روتر.
وظایف: اطمینان از استفاده از Repository مشترک و محاسبه صحیح خروجی.
وابستگی‌ها: unittest و RouterUptimeService.
محدودیت: هیچ درخواست واقعی به Zabbix ارسال نمی‌شود.
"""

import unittest

from application.equipment.uptime_service import RouterUptimeService


class FakeHealthRepository:
    def __init__(self, items):
        self.items = items
        self.requested_host_ids = []

    def get_host_items(self, host_id):
        self.requested_host_ids.append(str(host_id))
        return self.items


class RouterUptimeServiceTests(unittest.TestCase):

    def test_reads_items_from_shared_repository(self):
        repository = FakeHealthRepository([
            {
                "itemid": "123",
                "key_": "system.hw.uptime[hrSystemUptime.0]",
                "lastclock": "1000",
                "lastvalue": "500",
            }
        ])

        service = RouterUptimeService(repository=repository, clock=1020)
        result = service.get_uptime("1050")

        self.assertEqual(repository.requested_host_ids, ["1050"])
        self.assertEqual(result["itemid"], "123")
        self.assertEqual(result["uptime_seconds"], 520)
        self.assertEqual(result["last_boot_timestamp"], 500)
        self.assertTrue(result["fresh"])

    def test_no_uptime_item_returns_unknown_sample(self):
        repository = FakeHealthRepository([])
        service = RouterUptimeService(repository=repository, clock=1020)

        result = service.get_uptime("1050")

        self.assertFalse(result["fresh"])
        self.assertIsNone(result["uptime_seconds"])
        self.assertIsNone(result["itemid"])

    def test_custom_max_age_is_respected(self):
        repository = FakeHealthRepository([
            {
                "itemid": "123",
                "key_": "system.hw.uptime[hrSystemUptime.0]",
                "lastclock": "1000",
                "lastvalue": "500",
            }
        ])

        service = RouterUptimeService(
            repository=repository,
            clock=1181,
            max_age_seconds=180,
        )

        result = service.get_uptime("1050")
        self.assertFalse(result["fresh"])


if __name__ == "__main__":
    unittest.main()
