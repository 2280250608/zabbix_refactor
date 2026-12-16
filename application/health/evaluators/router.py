"""
مسئولیت: ارزیابی سلامت و دسترس‌پذیری Router.
وظایف: بررسی مستقل SNMP، تعیین دسترس‌پذیری با یک نمونه ICMP و Triggerهای اطلاع‌رسانی.
وابستگی‌ها: توابع مشترک ارزیاب و HealthRepository.
محدودیت: خرابی ICMP به‌تنهایی وضعیت سلامت کلی را تغییر نمی‌دهد.
"""

import time
import threading

from application.health.network_instability import analyze_network_instability
from application.health.evaluators.base import (
    find_item, is_data_fresh, value_is_one, add_notification,
    filter_triggers,
)


class RouterEvaluator:
    def __init__(self, repository, clock=None):
        self.repository = repository
        self.clock = clock or time.time
        self._severe_states = {}
        self._severe_lock = threading.RLock()

    def _confirmed_ping(self, ping_item, loss_item, timeout, now=None):
        """
        وضعیت شبکه از آخرین نمونه معتبر ICMP loss تعیین می‌شود.
        نبود یا نامعتبر بودن Loss به معنی نامشخص بودن پایش است.
        """
        now = self.clock() if now is None else float(now)
        if not is_data_fresh(loss_item, timeout, now):
            return "unknown"

        try:
            loss = float(loss_item["lastvalue"])
        except (KeyError, TypeError, ValueError):
            return "unknown"

        if not 0.0 <= loss <= 100.0:
            return "unknown"

        if loss <= 2.0:
            return "available"

        if loss <= 98.0:
            return "unstable"

        return "disconnected"

    def _active_severe_result(self, item_id, fallback):
        with self._severe_lock:
            event = self._severe_states.get(str(item_id))
            if event is None:
                return fallback
            return {
                "severe": True,
                "transitions": event["transitions"],
                "sample_count": event["sample_count"],
                "window_size": 5,
                "start_clock": event["start_clock"],
                "end_clock": event["end_clock"],
            }

    @staticmethod
    def _network_state(value):
        try:
            loss = float(value)
        except (TypeError, ValueError):
            return None

        if not 0 <= loss <= 100:
            return None
        if loss <= 2:
            return "connected"
        if loss > 98:
            return "disconnected"
        return "unstable"

    def _severe_network_instability(self, loss_item, timeout, now):
        empty = {
            "severe": False,
            "transitions": 0,
            "sample_count": 0,
            "window_size": 5,
            "start_clock": None,
            "end_clock": None,
        }
        if not loss_item or not loss_item.get("itemid"):
            return empty

        item_id = str(loss_item["itemid"])
        if not is_data_fresh(loss_item, timeout, now):
            return self._active_severe_result(item_id, empty)

        try:
            loss = float(loss_item["lastvalue"])
            if not 0.0 <= loss <= 100.0:
                return self._active_severe_result(item_id, empty)

            records = self.repository.get_history(
                item_id, limit=5, history_type=0
            ) or []
            samples = list(reversed(records))
            result = analyze_network_instability(samples)
        except Exception:
            return self._active_severe_result(item_id, empty)

        with self._severe_lock:
            event = self._severe_states.get(item_id)

            if event is None:
                if not result.get("severe"):
                    return result

                self._severe_states[item_id] = {
                    "start_clock": result["start_clock"],
                    "end_clock": result["end_clock"],
                    "last_clock": result["end_clock"],
                    "transitions": result["transitions"],
                    "sample_count": result["sample_count"],
                    "recovery_state": None,
                    "recovery_count": 0,
                    "recovery_start": None,
                }
                return dict(result)

            for record in samples:
                try:
                    clock = int(record["clock"])
                except (KeyError, TypeError, ValueError):
                    continue

                if clock <= event["last_clock"]:
                    continue

                state = self._network_state(record.get("value"))
                event["last_clock"] = clock
                event["end_clock"] = clock

                if state is None:
                    event["recovery_state"] = None
                    event["recovery_count"] = 0
                    event["recovery_start"] = None
                    continue

                if state == event["recovery_state"]:
                    event["recovery_count"] += 1
                else:
                    event["recovery_state"] = state
                    event["recovery_count"] = 1
                    event["recovery_start"] = clock

                if event["recovery_count"] >= 4:
                    del self._severe_states[item_id]
                    return empty

            return {
                "severe": True,
                "transitions": event["transitions"],
                "sample_count": event["sample_count"],
                "window_size": 5,
                "start_clock": event["start_clock"],
                "end_clock": event["end_clock"],
            }

    def evaluate(self, items, triggers, config, default_timeout, severity, now=None):
        timeout = int(config.get("data_timeout", default_timeout))
        now = self.clock() if now is None else float(now)
        snmp_name = "Mikrotik: SNMP agent availability"
        ping_name = "Mikrotik: ICMP ping"

        snmp_item = find_item(items, snmp_name)
        snmp_status = (
            "healthy"
            if is_data_fresh(snmp_item, timeout, now)
            and value_is_one(snmp_item)
            else "unknown"
        )

        ping_item = find_item(items, ping_name)
        loss_item = find_item(items, "Mikrotik: ICMP loss")
        ping_status = self._confirmed_ping(
            ping_item, loss_item, timeout, now
        )
        severe_network_instability = self._severe_network_instability(
            loss_item, timeout, now
        )

        if ping_status == "disconnected":
            status = "disconnected"
        elif ping_status == "unstable":
            status = "unstable"
        elif ping_status == "available":
            status = "healthy"
        else:
            status = "unknown"

        notifications = []
        if ping_status == "disconnected":
            add_notification(
                notifications, "router", "Router ICMP ping is unavailable"
            )
        elif ping_status == "unstable":
            add_notification(
                notifications, "router", "Router ICMP connection is unstable"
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
            elif not is_data_fresh(item, timeout, now):
                icmp_results[name] = "unknown"
                icmp_unknowns.append(name)
            else:
                try:
                    value = float(item["lastvalue"])
                    if kind == "loss" and not 0.0 <= value <= 100.0:
                        raise ValueError("ICMP loss outside valid range")
                    icmp_results[name] = value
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
                related, timeout, now
            ):
                active.append(description)

        return {
            "status": status,
            "snmp_status": snmp_status,
            "ping_status": ping_status,
            "severe_network_instability": severe_network_instability,
            "items": {snmp_name: snmp_status, **icmp_results},
            "unknowns": (
                [snmp_name + ": missing or outdated monitoring data"]
                if snmp_status == "unknown" else []
            ),
            "icmp_unknowns": icmp_unknowns,
            "active_triggers": active,
            "notifications": notifications,
        }
