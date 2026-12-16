"""
مسئولیت: ارزیابی وضعیت رابط WiFi روتر.
وظایف: بررسی تازه بودن و مقدار Operational status.
وابستگی‌ها: توابع مشترک ارزیاب.
محدودیت: اثر WiFi بر سلامت کلی توسط تنظیم router.wifi کنترل می‌شود.
"""

from application.health.evaluators.base import (
    find_item, is_data_fresh, add_problem, equipment_problems,
)


class WiFiEvaluator:
    def evaluate(self, items, router_config, default_timeout, severity, now=None):
        config = router_config.get("wifi", {})
        if not config.get("enabled", False):
            return {
                "status": "disabled", "affects_health": False,
                "problems": [], "unknowns": [],
            }, []

        interface = config.get("interface_name", "wifi1")
        name = "Interface %s(): Operational status" % interface
        timeout = int(router_config.get("data_timeout", default_timeout))
        item = find_item(items, name)
        affects = bool(config.get("interface_status_affects_health", True))
        problems = []

        if not is_data_fresh(item, timeout, now):
            return {
                "status": "unknown",
                "affects_health": affects,
                "reason": "Wi-Fi interface data is missing or outdated.",
                "problems": [],
                "unknowns": [name + ": missing or outdated monitoring data"],
            }, problems

        try:
            value = int(float(item["lastvalue"]))
        except (KeyError, TypeError, ValueError):
            value = None

        status = (
            "unknown" if value is None
            else "healthy" if value == 1
            else "problem"
        )

        if status == "problem":
            add_problem(
                problems, "wifi",
                "Wi-Fi interface is not operational", severity
            )

        return {
            "status": status,
            "interface_status": value,
            "affects_health": affects,
            "problems": equipment_problems(problems, "wifi"),
            "unknowns": (
                ["Wi-Fi interface status value is invalid."]
                if status == "unknown" else []
            ),
        }, problems
