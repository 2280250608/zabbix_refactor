"""
مسئولیت: هماهنگی ارزیاب‌های تجهیزات و تولید نتیجه یکپارچه.
وظایف: دریافت داده، اجرای ارزیاب‌ها و جمع‌آوری مشکلات و Unknownها.
وابستگی‌ها: HealthRepository و ارزیاب‌های تجهیزات.
محدودیت: وضعیت نهایی با رفتار تأییدشده مبدأ تعیین می‌شود.
"""

from datetime import datetime
import time

from application.health.evaluators.router import RouterEvaluator
from application.health.evaluators.nvr import NVREvaluator
from application.health.evaluators.camera import CameraEvaluator
from application.health.evaluators.wifi import WiFiEvaluator
from application.health.evaluators.base import add_unknown
from application.health.status_resolver import resolve_status


class HealthEvaluator:
    def __init__(self, repository, config, clock=None):
        self.repository = repository
        self.config = config
        self.router = RouterEvaluator(repository, clock=clock)
        self.nvr = NVREvaluator()
        self.cameras = CameraEvaluator()
        self.wifi = WiFiEvaluator()
        self.clock = clock or time.time

    @staticmethod
    def _mark_downstream_unknown(equipment, router_status="disconnected"):
        """در قطع یا ناپایداری روتر، نتیجه تجهیزات پایین‌دستی قابل اتکا نیست."""

        reason = (
            "Router is unstable; downstream equipment cannot be evaluated reliably."
            if router_status == "unstable"
            else "Router is disconnected; downstream equipment cannot be evaluated."
        )

        for name, item in equipment.items():
            if name == "router" or not isinstance(item, dict):
                continue

            item["status"] = "unknown"
            item["problems"] = []
            item["unknowns"] = [reason]
            item["active_triggers"] = []

        wifi = equipment.get("wifi")
        if isinstance(wifi, dict):
            # Presenter وضعیت رابط را از این فیلد استخراج می‌کند.
            wifi["interface_status"] = None
            wifi["reason"] = reason

        nvr = equipment.get("nvr")
        if isinstance(nvr, dict):
            nvr_items = nvr.get("items")
            if isinstance(nvr_items, dict):
                for name in nvr_items:
                    nvr_items[name] = "unknown"

        cameras = equipment.get("cameras")
        if isinstance(cameras, dict):
            camera_items = cameras.get("cameras")
            if not isinstance(camera_items, list):
                camera_items = []

            cameras["healthy"] = 0
            cameras["failed"] = 0
            cameras["unknown"] = len(camera_items)

            for camera in camera_items:
                camera["status"] = "unknown"
                camera["ping"] = "unknown"
                camera["snapshot"] = "unknown"

    def evaluate(self, host_id):
        health = self.config["health"]
        rules = self.config["equipment_rules"]
        labels = self.config.get("status_rules", {})
        severity = int(health.get("problem_severity_threshold", 2))
        timeout = int(health.get("data_timeout", 180))

        evaluation_time = float(self.clock())

        host = self.repository.get_host(host_id)
        triggers = self.repository.get_active_triggers(host_id, severity)
        items = self.repository.get_host_items(host_id)

        problems, unknowns, notifications = [], [], []
        equipment = {}
        router_config = rules.get("router", {})
        disconnected = False
        unstable = False

        if router_config.get("enabled", False):
            router_result = self.router.evaluate(
                items, triggers, router_config, timeout, severity,
                now=evaluation_time
            )
            disconnected = router_result["status"] == "disconnected"
            unstable = router_result["status"] == "unstable"
            equipment["router"] = router_result
            notifications.extend(router_result["notifications"])

            if (
                router_config.get("required", False)
                and not disconnected
                and not unstable
                and router_result["status"] == "unknown"
            ):
                add_unknown(
                    unknowns,
                    "ROUTER ICMP ping monitoring data is unavailable."
                )

            wifi_config = router_config.get("wifi", {})
            if wifi_config.get("enabled", False):
                wifi_result, wifi_problems = self.wifi.evaluate(
                    items, router_config, timeout, severity,
                    now=evaluation_time
                )
                equipment["wifi"] = wifi_result
                if (
                    router_config.get("required", False)
                    and wifi_config.get("interface_status_affects_health", True)
                    and not disconnected
                    and not unstable
                ):
                    problems.extend(wifi_problems)
                    if wifi_result["status"] == "unknown":
                        add_unknown(
                            unknowns,
                            "Wi-Fi interface monitoring data is unavailable."
                        )

        nvr_config = rules.get("nvr", {})
        if nvr_config.get("enabled", False):
            result, nvr_problems = self.nvr.evaluate(
                items, triggers, nvr_config, timeout, severity,
                now=evaluation_time
            )
            equipment["nvr"] = result
            if (
                nvr_config.get("required", False)
                and not disconnected
                and not unstable
            ):
                problems.extend(nvr_problems)
                if result["status"] == "unknown":
                    add_unknown(unknowns, "NVR monitoring data is unavailable.")

        camera_config = rules.get("cameras", {})
        if camera_config.get("enabled", False):
            result, camera_problems = self.cameras.evaluate(
                items, camera_config, timeout, severity,
                now=evaluation_time
            )
            equipment["cameras"] = result
            if (
                camera_config.get("required", False)
                and not disconnected
                and not unstable
            ):
                problems.extend(camera_problems)
                if result["status"] == "unknown":
                    for reason in result.get("unknowns", []):
                        add_unknown(unknowns, reason)

        for name in ("board", "pos"):
            item_config = rules.get(name, {})
            if not item_config.get("enabled", False):
                continue
            equipment[name] = {
                "status": "unknown",
                "reason": "Health monitoring rules are not implemented.",
                "problems": [],
                "unknowns": ["Health monitoring rules are not implemented."],
            }
            if item_config.get("required", False) and not unstable and not disconnected:
                add_unknown(
                    unknowns, name.upper()
                    + " health monitoring is not configured."
                )

        if disconnected or unstable:
            self._mark_downstream_unknown(
                equipment,
                "disconnected" if disconnected else "unstable"
            )

        status = resolve_status(
            disconnected, problems, unknowns,
            health.get("unknown_if_no_data", True),
            router_unstable=unstable
        )

        calculated_at = datetime.fromtimestamp(
            evaluation_time
        ).astimezone().isoformat()

        return {
            "host_id": str(host_id),
            "host_name": host["name"],
            "status": status,
            "status_label": labels.get(status, status),
            "calculated_at": calculated_at,
            "problems": problems,
            "unknowns": unknowns,
            "disconnected_count": 1 if disconnected else 0,
            "unstable_count": 1 if unstable else 0,
            "notifications": notifications,
            "equipment": equipment,
        }
