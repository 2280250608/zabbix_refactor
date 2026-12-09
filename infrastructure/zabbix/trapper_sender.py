# -*- coding: utf-8 -*-
"""
مسئولیت: ارسال عمومی مقادیر به Zabbix Trapper.
وظایف:
- اجرای zabbix_sender برای هر Host و Item Key
- بررسی نتیجه اجرای فرمان و پاسخ Zabbix
- فراهم‌کردن Runner قابل تزریق برای تست
وابستگی‌ها: subprocess
محدودیت: این کلاس منطق هشدار، سلامت یا مجوز عملیات را تعیین نمی‌کند.
"""

import subprocess


class ZabbixTrapperSender:
    """ارسال‌کننده عمومی مقادیر به Zabbix Trapper."""

    def __init__(
        self,
        executable="zabbix_sender",
        runner=None,
        server="127.0.0.1",
        port="10051",
    ):
        self.executable = executable
        self.runner = runner or subprocess.run
        self.server = str(server)
        self.port = str(port)

    def send_value(self, host_name, key, value):
        """یک مقدار را برای Host و کلید مشخص‌شده ارسال می‌کند."""
        if not str(host_name).strip():
            raise ValueError("host_name must not be empty.")

        if not str(key).strip():
            raise ValueError("key must not be empty.")

        command = [
            self.executable,
            "-z", self.server,
            "-p", self.port,
            "-s", str(host_name),
            "-k", str(key),
            "-o", str(value),
        ]

        try:
            result = self.runner(
                command,
                capture_output=True,
                text=True,
                timeout=15,
            )
        except Exception as error:
            raise RuntimeError(
                "Zabbix Sender execution failed."
            ) from error

        output = (result.stdout or "") + (result.stderr or "")

        if (
            result.returncode != 0
            or "processed: 1; failed: 0" not in output
        ):
            raise RuntimeError(
                "Zabbix rejected value for %s." % key
            )

        return True
