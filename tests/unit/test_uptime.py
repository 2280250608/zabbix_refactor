# -*- coding: utf-8 -*-
"""
مسئولیت: آزمون محاسبه‌گر Uptime روتر.
وظایف: بررسی انتخاب نمونه، اولویت کلید، اعتبار زمانی و محاسبه Boot.
وابستگی‌ها: unittest و domain.equipment.uptime.
محدودیت: تمام آزمون‌ها مستقل و بدون ارتباط با Zabbix هستند.
"""

import unittest

from domain.equipment.uptime import get_router_uptime_info


HW = "system.hw.uptime[hrSystemUptime.0]"
NET = "system.net.uptime[sysUpTime.0]"


class RouterUptimeTests(unittest.TestCase):

    def test_selects_newest_sample(self):
        items = [
            {"itemid": "1", "key_": HW, "lastclock": "1000", "lastvalue": "500"},
            {"itemid": "2", "key_": NET, "lastclock": "1010", "lastvalue": "600"},
        ]
        result = get_router_uptime_info(items, now=1020)
        self.assertEqual(result["itemid"], "2")
        self.assertEqual(result["uptime_seconds"], 610)
        self.assertEqual(result["last_boot_timestamp"], 410)

    def test_hardware_key_wins_when_clocks_are_equal(self):
        items = [
            {"itemid": "1", "key_": NET, "lastclock": "1000", "lastvalue": "400"},
            {"itemid": "2", "key_": HW, "lastclock": "1000", "lastvalue": "500"},
        ]
        result = get_router_uptime_info(items, now=1010)
        self.assertEqual(result["itemid"], "2")

    def test_ignores_unknown_keys(self):
        items = [
            {"itemid": "1", "key_": "system.uptime", "lastclock": "1000", "lastvalue": "500"},
        ]
        result = get_router_uptime_info(items, now=1010)
        self.assertFalse(result["fresh"])
        self.assertIsNone(result["itemid"])

    def test_ignores_invalid_samples(self):
        items = [
            {"itemid": "1", "key_": HW, "lastclock": "0", "lastvalue": "500"},
            {"itemid": "2", "key_": NET, "lastclock": "1000", "lastvalue": "nan"},
            {"itemid": "3", "key_": HW, "lastclock": "1000", "lastvalue": "-1"},
        ]
        result = get_router_uptime_info(items, now=1010)
        self.assertIsNone(result["itemid"])

    def test_sample_at_max_age_is_fresh(self):
        items = [
            {"itemid": "1", "key_": HW, "lastclock": "1000", "lastvalue": "500"},
        ]
        result = get_router_uptime_info(items, now=1180, max_age_seconds=180)
        self.assertTrue(result["fresh"])
        self.assertEqual(result["age_seconds"], 180)

    def test_sample_over_max_age_is_stale(self):
        items = [
            {"itemid": "1", "key_": HW, "lastclock": "1000", "lastvalue": "500"},
        ]
        result = get_router_uptime_info(items, now=1181, max_age_seconds=180)
        self.assertFalse(result["fresh"])
        self.assertIsNone(result["uptime_seconds"])
        self.assertIsNone(result["last_boot_timestamp"])

    def test_future_clock_has_zero_age(self):
        items = [
            {"itemid": "1", "key_": HW, "lastclock": "1100", "lastvalue": "500"},
        ]
        result = get_router_uptime_info(items, now=1000)
        self.assertEqual(result["age_seconds"], 0)
        self.assertEqual(result["uptime_seconds"], 500)

    def test_boot_timestamp_is_none_when_uptime_exceeds_clock(self):
        items = [
            {"itemid": "1", "key_": HW, "lastclock": "1000", "lastvalue": "1200"},
        ]
        result = get_router_uptime_info(items, now=1010)
        self.assertIsNone(result["last_boot_timestamp"])

    def test_empty_items(self):
        result = get_router_uptime_info([], now=1000)
        self.assertFalse(result["fresh"])
        self.assertIsNone(result["uptime_seconds"])
        self.assertIsNone(result["itemid"])


if __name__ == "__main__":
    unittest.main()
