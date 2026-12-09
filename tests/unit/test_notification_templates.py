"""
مسئولیت: آزمون قالب‌بندی فارسی اعلان مشکلات خودرو.
وابستگی‌ها: unittest و ماژول قالب‌بندی اعلان.
محدودیت: بدون ارتباط شبکه یا دسترسی به Zabbix.
"""

import unittest

from application.notifications.templates import (
    severity_label,
    to_jalali,
    persian_digits,
    translate_problem_title,
    vehicle_problems_message,
    problem_start_details,
    reboot_alert_message,
)


class NotificationTemplateTests(unittest.TestCase):

    def test_severity_labels(self):
        self.assertEqual(severity_label(5), "بحرانی")
        self.assertEqual(severity_label(2), "هشدار")
        self.assertEqual(severity_label("invalid"), "نامشخص")

    def test_gregorian_to_jalali(self):
        self.assertEqual(to_jalali(2026, 3, 21), (1405, 1, 1))

    def test_persian_digits(self):
        self.assertEqual(persian_digits(1050), "۱۰۵۰")

    def test_camera_translation(self):
        self.assertEqual(
            translate_problem_title("Camera 2: Unreachable"),
            "ارتباط با دوربین شماره 2 قطع شده است",
        )

    def test_cpu_translation(self):
        self.assertEqual(
            translate_problem_title("High CPU utilization"),
            "میزان استفاده از پردازنده خودرو بیش از حد مجاز است",
        )

    def test_router_translation(self):
        self.assertEqual(
            translate_problem_title("Mikrotik: High memory utilization"),
            "میزان استفاده از حافظه روتر بیش از حد مجاز است",
        )

    def test_unknown_title_is_not_exposed(self):
        result = translate_problem_title("Unknown English trigger")
        self.assertNotIn("Unknown English", result)
        self.assertIn("هشدار فنی", result)

    def test_invalid_clock(self):
        self.assertEqual(
            problem_start_details("invalid"),
            ("نامشخص", "نامشخص", "نامشخص"),
        )

    def test_message_contains_vehicle_and_problem(self):
        message = vehicle_problems_message("1050", [{
            "name": "Camera 2: Unreachable",
            "severity": 4,
            "clock": "invalid",
        }])

        self.assertIn("خودرو: 1050", message)
        self.assertIn("تعداد مشکلات: 1", message)
        self.assertIn("ارتباط با دوربین شماره 2 قطع شده است", message)
        self.assertIn("شدت: بالا", message)
        self.assertIn("تاریخ شروع: نامشخص", message)

    def test_invalid_vehicle_and_problem_list(self):
        with self.assertRaises(ValueError):
            vehicle_problems_message("car-1050", [])

        with self.assertRaises(ValueError):
            vehicle_problems_message("1050", {})


    def test_reboot_alert_message(self):
        from domain.alerts.policies import ALERT_LABELS

        message = reboot_alert_message(
            "1050",
            "reboot",
            1795500000,
            1795490000,
        )

        self.assertIn("خودرو: 1050", message)
        self.assertIn(ALERT_LABELS["reboot"], message)
        self.assertIn("زمان تشخیص:", message)
        self.assertIn("زمان راه‌اندازی روتر:", message)

    def test_overnight_alert_message(self):
        message = reboot_alert_message(
            "1050",
            "overnight",
            1795500000,
            1795400000,
        )
        self.assertIn("خودرو: 1050", message)

    def test_reboot_alert_message_rejects_invalid_input(self):
        with self.assertRaises(ValueError):
            reboot_alert_message("car-1050", "reboot", 100, 90)

        with self.assertRaises(ValueError):
            reboot_alert_message("1050", "invalid", 100, 90)


if __name__ == "__main__":
    unittest.main()
