# -*- coding: utf-8 -*-
"""
مسئولیت: آزمون Sender عمومی Zabbix Trapper.
وظایف: بررسی فرمان، پاسخ موفق و مدیریت خطاها با Runner ساختگی.
وابستگی‌ها: unittest.mock و ZabbixTrapperSender
محدودیت: هیچ فرمان واقعی zabbix_sender اجرا نمی‌شود.
"""

import unittest
from unittest.mock import Mock

from infrastructure.zabbix.trapper_sender import ZabbixTrapperSender


class ZabbixTrapperSenderTests(unittest.TestCase):

    def test_send_value_success(self):
        runner = Mock(return_value=Mock(
            returncode=0,
            stdout="processed: 1; failed: 0",
            stderr="",
        ))

        sender = ZabbixTrapperSender(runner=runner)
        result = sender.send_value(
            "1050", "fleet.router.reboot_alert", 0
        )

        self.assertTrue(result)
        runner.assert_called_once()

        command = runner.call_args[0][0]
        self.assertEqual(command[command.index("-s") + 1], "1050")
        self.assertEqual(
            command[command.index("-k") + 1],
            "fleet.router.reboot_alert",
        )
        self.assertEqual(command[command.index("-o") + 1], "0")

    def test_rejects_empty_host(self):
        sender = ZabbixTrapperSender(runner=Mock())

        with self.assertRaises(ValueError):
            sender.send_value("", "some.key", 1)

    def test_rejects_empty_key(self):
        sender = ZabbixTrapperSender(runner=Mock())

        with self.assertRaises(ValueError):
            sender.send_value("1050", "", 1)

    def test_rejects_failed_result(self):
        runner = Mock(return_value=Mock(
            returncode=1,
            stdout="",
            stderr="failed",
        ))
        sender = ZabbixTrapperSender(runner=runner)

        with self.assertRaises(RuntimeError):
            sender.send_value("1050", "some.key", 1)

    def test_rejects_unprocessed_value(self):
        runner = Mock(return_value=Mock(
            returncode=0,
            stdout="processed: 0; failed: 1",
            stderr="",
        ))
        sender = ZabbixTrapperSender(runner=runner)

        with self.assertRaises(RuntimeError):
            sender.send_value("1050", "some.key", 1)

    def test_sanitizes_execution_error(self):
        runner = Mock(side_effect=OSError("private system detail"))
        sender = ZabbixTrapperSender(runner=runner)

        with self.assertRaisesRegex(
            RuntimeError, "Zabbix Sender execution failed"
        ) as context:
            sender.send_value("1050", "some.key", 1)

        self.assertNotIn("private system detail", str(context.exception))


if __name__ == "__main__":
    unittest.main()
