# -*- coding: utf-8 -*-
"""
مسئولیت: آزمون سیاست تشخیص هشدارهای Reboot و Overnight.
وظایف: بررسی نمونه جدید، تغییر Boot، تکرار هشدار و حفظ وضعیت قبلی.
وابستگی‌ها: unittest و domain.alerts.reboot_policy.
محدودیت: آزمون‌ها کاملاً مستقل و بدون عملیات جانبی هستند.
"""

import unittest
from datetime import datetime, timedelta, timezone

from domain.alerts.reboot_policy import evaluate_reboot_alerts


TEHRAN = timezone(timedelta(hours=3, minutes=30))


def timestamp(year, month, day, hour, minute=0, second=0):
    return int(datetime(
        year, month, day, hour, minute, second, tzinfo=TEHRAN
    ).timestamp())


class RebootPolicyTests(unittest.TestCase):

    def test_first_sample_initializes_state_without_reboot(self):
        result = evaluate_reboot_alerts(
            {
                "fresh": True,
                "last_update": 100000,
                "age_seconds": 10,
                "uptime_seconds": 1000,
                "itemid": "123",
            },
            reboot_trigger_exists=True,
            overnight_trigger_exists=True,
        )
        self.assertTrue(result["changed"])
        self.assertEqual(result["alerts"], [])
        self.assertEqual(result["record"]["last_sample_uptime"], 990)

    def test_detects_reboot_with_same_item_and_same_day(self):
        clock = timestamp(2026, 11, 24, 12)
        previous_clock = clock - 300
        previous_uptime = 1000
        current_uptime = 100

        result = evaluate_reboot_alerts(
            {
                "fresh": True,
                "last_update": clock,
                "age_seconds": 0,
                "uptime_seconds": current_uptime,
                "itemid": "123",
            },
            previous_record={
                "last_sample_clock": previous_clock,
                "last_sample_uptime": previous_uptime,
                "last_sample_itemid": "123",
                "legacy_extra_field": "preserve",
            },
            reboot_trigger_exists=True,
        )

        self.assertIn("reboot", result["alerts"])
        self.assertEqual(
            result["record"]["legacy_extra_field"], "preserve"
        )

    def test_does_not_detect_reboot_when_item_changes(self):
        clock = timestamp(2026, 11, 24, 12)
        result = evaluate_reboot_alerts(
            {
                "fresh": True,
                "last_update": clock,
                "age_seconds": 0,
                "uptime_seconds": 100,
                "itemid": "new-item",
            },
            previous_record={
                "last_sample_clock": clock - 300,
                "last_sample_uptime": 1000,
                "last_sample_itemid": "old-item",
            },
            reboot_trigger_exists=True,
        )
        self.assertNotIn("reboot", result["alerts"])

    def test_does_not_repeat_reboot_for_same_boot(self):
        clock = timestamp(2026, 11, 24, 12)
        boot = clock - 100

        result = evaluate_reboot_alerts(
            {
                "fresh": True,
                "last_update": clock,
                "age_seconds": 0,
                "uptime_seconds": 100,
                "itemid": "123",
            },
            previous_record={
                "last_sample_clock": clock - 300,
                "last_sample_uptime": 1000,
                "last_sample_itemid": "123",
                "last_reboot_alert_boot": str(boot),
            },
            reboot_trigger_exists=True,
        )
        self.assertNotIn("reboot", result["alerts"])

    def test_does_not_alert_when_problem_is_already_active(self):
        clock = timestamp(2026, 11, 24, 12)
        result = evaluate_reboot_alerts(
            {
                "fresh": True,
                "last_update": clock,
                "age_seconds": 0,
                "uptime_seconds": 100,
                "itemid": "123",
            },
            previous_record={
                "last_sample_clock": clock - 300,
                "last_sample_uptime": 1000,
                "last_sample_itemid": "123",
            },
            reboot_trigger_exists=True,
            reboot_problem_active=True,
        )
        self.assertNotIn("reboot", result["alerts"])

    def test_detects_overnight_boot(self):
        clock = timestamp(2026, 11, 24, 8)
        boot = timestamp(2026, 11, 23, 20)
        uptime_seconds = clock - boot

        result = evaluate_reboot_alerts(
            {
                "fresh": True,
                "last_update": clock,
                "age_seconds": 0,
                "uptime_seconds": uptime_seconds,
                "itemid": "123",
            },
            overnight_trigger_exists=True,
        )
        self.assertIn("overnight", result["alerts"])

    def test_stale_sample_does_not_change_state(self):
        previous = {"last_sample_clock": 1000, "custom": "keep"}
        result = evaluate_reboot_alerts(
            {"fresh": False},
            previous_record=previous,
            reboot_trigger_exists=True,
        )
        self.assertFalse(result["changed"])
        self.assertEqual(result["record"], {
            **previous,
            "last_sample_uptime": None,
            "last_sample_itemid": None,
            "last_boot_timestamp": None,
            "last_reboot_alert_boot": None,
            "last_overnight_alert_boot": None,
        })

    def test_same_sample_is_not_processed_twice(self):
        result = evaluate_reboot_alerts(
            {
                "fresh": True,
                "last_update": 1000,
                "age_seconds": 0,
                "uptime_seconds": 500,
                "itemid": "123",
            },
            previous_record={
                "last_sample_clock": 1000,
                "last_sample_uptime": 400,
                "last_sample_itemid": "123",
            },
        )
        self.assertFalse(result["changed"])
        self.assertEqual(result["alerts"], [])


if __name__ == "__main__":
    unittest.main()
