"""
مسئولیت: ارزیابی سلامت و دسترس‌پذیری Router.
وظایف: بررسی SNMP، سه نمونه متوالی ICMP و Triggerهای اطلاع‌رسانی.
وابستگی‌ها: توابع مشترک ارزیاب و HealthRepository.
محدودیت: خرابی ICMP به‌تنهایی وضعیت سلامت کلی را تغییر نمی‌دهد.
"""

import time

from application.health.evaluators.base import (
    find_item, is_data_fresh, value_is_one, add_notification,
    filter_triggers,
)


class RouterEvaluator:
    def __init__(self, repository, clock=None):
        self.repository = repository
        self.clock = clock or time.time

    def _confirmed_ping(self, ping_item, loss_item, timeout):
        """
        نتیجه سه بسته ICMP در یک اجرای Zabbix را از ICMP loss می‌خواند.
        تاریخچه چند اجرای یک‌دقیقه‌ای نباید با هم ترکیب شود.
        """
        if not is_data_fresh(ping_item, timeout, self.clock()):
            return "unknown"

        if not is_data_fresh(loss_item, timeout, self.clock()):
            return "unknown"

        try:
            ping_clock = int(ping_item["lastclock"])
            loss_clock = int(loss_item["lastclock"])
            ping_value = float(ping_item["lastvalue"])
            loss_value = float(loss_item["lastvalue"])
        except (KeyError, TypeError, ValueError):
            return "unknown"

        # هر دو مقدار باید متعلق به یک چرخه بررسی باشند.
        if abs(ping_clock - loss_clock) > 30:
            return "unknown"

        if ping_value not in (0.0, 1.0):
            return "unknown"

        if not 0.0 <= loss_value <= 100.0:
            return "unknown"

        if loss_value == 0.0 and ping_value == 1.0:
            return "available"

        if loss_value == 100.0 and ping_value == 0.0:
            return "disconnected"

        if 0.0 < loss_value < 100.0 and ping_value == 1.0:
            return "unstable"

        # ناسازگاری بین Ping و Loss
        return "unknown"

    def evaluate(self, items, triggers, config, default_timeout, severity):
        timeout = int(config.get("data_timeout", default_timeout))
        snmp_name = "Mikrotik: SNMP agent availability"
        ping_name = "Mikrotik: ICMP ping"

        snmp_item = find_item(items, snmp_name)
        snmp_status = (
            "healthy"
            if is_data_fresh(snmp_item, timeout, self.clock())
            and value_is_one(snmp_item)
            else "unknown"
        )

        ping_item = find_item(items, ping_name)
        loss_item = find_item(items, "Mikrotik: ICMP loss")
        ping_status = self._confirmed_ping(
            ping_item, loss_item, timeout
        )

        if ping_status == "disconnected":
            status = "disconnected"
        elif ping_status == "available":
            status = "healthy"
        else:
            status = "unknown"

        notifications = []
        if ping_status == "disconnected":
            add_notification(
                notifications, "router", "Router ICMP ping is unavailable"
            )

        icmp_results = {}
        icmp_unknowns = []
        for name, kind in (
            ("Mikrotik: ICMP ping", "ping"),
            ("Mikrotik: ICMP loss", "loss"),
            ("Mikrotik: ICMP response time", "response_time"),
        ):
            item = find_item(items, name)
            if kind == "ping":
                icmp_results[name] = ping_status
                if ping_status == "unknown":
                    icmp_unknowns.append(name)
            elif not is_data_fresh(item, timeout, self.clock()):
                icmp_results[name] = "unknown"
                icmp_unknowns.append(name)
            else:
                try:
                    icmp_results[name] = float(item["lastvalue"])
                except (KeyError, TypeError, ValueError):
                    icmp_results[name] = "unknown"
                    icmp_unknowns.append(name)

        trigger_map = {
            "Mikrotik: Unavailable by ICMP ping": "Mikrotik: ICMP ping",
            "Mikrotik: High ICMP ping loss": "Mikrotik: ICMP loss",
            "Mikrotik: High ICMP ping response time":
                "Mikrotik: ICMP response time",
        }
        active = []
        for trigger in filter_triggers(triggers, config):
            description = trigger.get("description")
            related = find_item(items, trigger_map.get(description, ""))
            if description in trigger_map and is_data_fresh(
                related, timeout, self.clock()
            ):
                active.append(description)

        return {
            "status": status,
            "snmp_status": snmp_status,
            "ping_status": ping_status,
            "items": {snmp_name: snmp_status, **icmp_results},
            "unknowns": (
                [snmp_name + ": missing or outdated monitoring data"]
                if snmp_status == "unknown" else []
            ),
            "icmp_unknowns": icmp_unknowns,
            "active_triggers": active,
            "notifications": notifications,
        }
