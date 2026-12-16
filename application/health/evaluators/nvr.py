"""
مسئولیت: ارزیابی سلامت سرویس‌ها و دسترسی NVR.
وظایف: بررسی ICMP، HTTP، RTSP و Triggerهای مرتبط.
وابستگی‌ها: توابع مشترک ارزیاب.
محدودیت: فقط داده‌های تازه و Itemهای فعال در ارزیابی لحاظ می‌شوند.
"""

from application.health.evaluators.base import (
    find_item, is_data_fresh, value_is_one, add_problem,
    equipment_problems, filter_triggers,
)


class NVREvaluator:
    def evaluate(self, items, triggers, config, default_timeout, severity, now=None):
        timeout = int(config.get("data_timeout", default_timeout))
        definitions = (
            ("NVR: ICMP ping", "NVR is unreachable by ICMP"),
            ("NVR: HTTP service status", "NVR HTTP service unavailable"),
            ("NVR: RTSP service status", "NVR RTSP service unavailable"),
        )

        problems = []
        unknowns = []
        results = {}

        for name, description in definitions:
            item = find_item(items, name)
            if not is_data_fresh(item, timeout, now):
                results[name] = "unknown"
                unknowns.append(name + ": missing or outdated monitoring data")
            elif not value_is_one(item):
                results[name] = "problem"
                add_problem(problems, "nvr", description, severity)
            else:
                results[name] = "healthy"

        if "problem" in results.values():
            status = "problem"
        elif "unknown" in results.values():
            status = "unknown"
        else:
            status = "healthy"

        trigger_map = {
            "NVR: Device unreachable": "NVR: ICMP ping",
            "NVR: HTTP service unavailable": "NVR: HTTP service status",
            "NVR: RTSP service unavailable": "NVR: RTSP service status",
        }
        active = []
        for trigger in filter_triggers(triggers, config, prefix="NVR:"):
            description = trigger.get("description")
            item = find_item(items, trigger_map.get(description, ""))
            if (
                description in trigger_map
                and is_data_fresh(item, timeout, now)
                and not value_is_one(item)
            ):
                active.append(description)

        return {
            "status": status,
            "items": results,
            "unknowns": unknowns,
            "active_triggers": active,
            "problems": equipment_problems(problems, "nvr"),
        }, problems
