# -*- coding: utf-8 -*-
"""
مسئولیت: ارسال چهار مقدار محاسبه‌شده سلامت خودرو به Zabbix.
وظایف:
- نگاشت وضعیت سلامت به مقدار عددی
- ارسال چهار Health Key از طریق Sender مشترک
وابستگی‌ها: ZabbixTrapperSender
محدودیت: این ماژول فقط مقادیر سلامت را ارسال می‌کند؛
Itemها باید قبلاً در Provisioning ساخته شده باشند.
"""

from infrastructure.zabbix.trapper_sender import ZabbixTrapperSender


STATUS_MAPPING = {
    "healthy": 0,
    "problem": 1,
    "unknown": 2,
    "disconnected": 3,
    "سالم": 0,
    "دارای مشکل": 1,
    "بدون داده": 2,
    "قطع ارتباط": 3,
}


class HealthSender:
    def __init__(self, executable="zabbix_sender", runner=None, sender=None):
        self.sender = sender or ZabbixTrapperSender(
            executable=executable,
            runner=runner,
        )

    def send_value(self, host_name, key, value):
        return self.sender.send_value(host_name, key, value)

    def send_vehicle_health(self, host_name, health_result):
        status = health_result.get("status")
        if status not in STATUS_MAPPING:
            raise ValueError("Invalid vehicle health status: %s" % status)

        problems = health_result.get("problems", [])
        unknowns = health_result.get("unknowns", [])

        values = {
            "vehicle.health.status": STATUS_MAPPING[status],
            "vehicle.health.problems": len(problems),
            "vehicle.health.unknowns": len(unknowns),
            "vehicle.health.disconnected": (
                1 if status in ("disconnected", "قطع ارتباط") else 0
            ),
        }

        for key, value in values.items():
            self.send_value(host_name, key, value)

        return values


def send_vehicle_health(host_name, health_result):
    """رابط تابعی برای سازگاری با کدهای فراخوان."""
    return HealthSender().send_vehicle_health(host_name, health_result)
