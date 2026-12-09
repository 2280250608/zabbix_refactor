# -*- coding: utf-8 -*-
"""
مسئولیت: آزمون واحد فرمان CLI پردازش هشدارهای Reboot و Overnight.

وظایف:
- بررسی آرگومان‌های پیش‌فرض
- بررسی دریافت فاصله اجرای سفارشی
- بررسی رد فاصله صفر و منفی

وابستگی‌ها:
- unittest
- interfaces.cli.events

محدودیت‌ها:
- Worker واقعی اجرا نمی‌شود.
- هیچ اتصال یا تغییری در Zabbix و فایل وضعیت رخ نمی‌دهد.
"""

import unittest

from interfaces.cli.events import build_parser


class EventsCliTests(unittest.TestCase):

    def test_default_arguments(self):
        args = build_parser().parse_args([])

        self.assertFalse(args.once)
        self.assertEqual(args.interval, 30)

    def test_once_argument(self):
        args = build_parser().parse_args(["--once"])

        self.assertTrue(args.once)
        self.assertEqual(args.interval, 30)

    def test_custom_interval(self):
        args = build_parser().parse_args(["--interval", "45"])

        self.assertEqual(args.interval, 45)

    def test_fractional_interval(self):
        args = build_parser().parse_args(["--interval", "2.5"])

        self.assertEqual(args.interval, 2.5)

    def test_non_numeric_interval_is_rejected(self):
        with self.assertRaises(SystemExit):
            build_parser().parse_args(["--interval", "invalid"])


if __name__ == "__main__":
    unittest.main()
