"""
مسئولیت: ساخت و همگام‌سازی Triggerهای تجهیزات خودرو.
وظایف: بارگذاری تعریف‌ها، جایگزینی Placeholderها، اعتبارسنجی و تطبیق Triggerها.
وابستگی‌ها: TriggerRepository و فایل JSON تنظیمات Trigger.
محدودیت: Trigger تکراری حذف نمی‌شود؛ در صورت Description تکراری فقط گزارش می‌شود.
"""

import json
import re
from pathlib import Path

from infrastructure.zabbix.repositories.trigger_repository import TriggerRepository
from infrastructure.zabbix.icmp_policy import IcmpPolicy


PROJECT_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_TRIGGER_CONFIG = PROJECT_ROOT / "config" / "triggers.json"

REQUIRED_FIELDS = ("name", "expression", "priority", "status")


def normalize_expression(expression):
    expression = str(expression).strip()
    expression = re.sub(r"\s*([,()\[\]])\s*", r"\1", expression)
    return " ".join(expression.split())


def load_trigger_definitions(config_path=None):
    path = Path(config_path) if config_path else DEFAULT_TRIGGER_CONFIG

    try:
        with path.open("r", encoding="utf-8") as file:
            data = json.load(file)
    except (OSError, ValueError):
        raise RuntimeError("Cannot load Trigger configuration.")

    definitions = data.get("triggers") if isinstance(data, dict) else None
    if not isinstance(definitions, list) or not definitions:
        raise ValueError("Trigger configuration must contain a non-empty list.")

    return definitions


def build_triggers(vehicle, icmp_packets=10):
    cameras = vehicle.get("cameras", [])
    if len(cameras) != 3:
        raise ValueError("Exactly three camera IP addresses are required.")

    replacements = {
        "{host}": str(vehicle["vehicle_id"]),
        "{nvr_ip}": str(vehicle["nvr_ip"]),
        "{camera1_ip}": str(cameras[0]),
        "{camera2_ip}": str(cameras[1]),
        "{camera3_ip}": str(cameras[2]),
        "{icmp_packets}": str(icmp_packets),
    }

    definitions = vehicle.get("_trigger_definitions")
    if not isinstance(definitions, list) or not definitions:
        raise ValueError("Trigger definitions were not supplied.")

    output = []
    names = set()

    for definition in definitions:
        if not isinstance(definition, dict):
            raise ValueError("Invalid Trigger definition.")

        missing = [field for field in REQUIRED_FIELDS if field not in definition]
        if missing:
            raise ValueError(
                "Trigger definition is missing fields: %s" % ", ".join(missing)
            )

        name = str(definition["name"])
        if name in names:
            raise ValueError("Duplicate Trigger name: %s" % name)
        names.add(name)

        expression = str(definition["expression"])
        for token, value in replacements.items():
            expression = expression.replace(token, value)

        if "{" in expression or "}" in expression:
            raise ValueError(
                "Unresolved placeholder in Trigger: %s" % name
            )

        try:
            priority = int(definition["priority"])
            status = int(definition["status"])
        except (TypeError, ValueError):
            raise ValueError("Invalid Trigger priority or status: %s" % name)

        if not 0 <= priority <= 5:
            raise ValueError("Trigger priority must be between 0 and 5.")
        if status not in (0, 1):
            raise ValueError("Trigger status must be 0 or 1.")

        output.append({
            "description": name,
            "expression": expression,
            "priority": priority,
            "status": status,
        })

    return output


class TriggerService:
    def __init__(
        self, repository=None, config_path=None, definitions=None, config=None
    ):
        self.repository = repository or TriggerRepository(config=config)
        self.config_path = config_path
        self.definitions = definitions
        self.config = config or {}

    def _icmp_packets(self):
        monitoring = self.config.get("monitoring", {})
        if not monitoring:
            return 10
        return IcmpPolicy(monitoring).packets

    def _definitions(self):
        if self.definitions is not None:
            return self.definitions
        return load_trigger_definitions(self.config_path)

    def validate(self, vehicle):
        """تعریف Triggerها و Placeholderها را بدون تغییر Zabbix بررسی می‌کند."""
        vehicle_data = dict(vehicle)
        vehicle_data["_trigger_definitions"] = self._definitions()
        return build_triggers(
            vehicle_data,
            icmp_packets=self._icmp_packets(),
        )

    def configure(self, host_id, vehicle, tracker=None):
        expected = self.validate(vehicle)
        existing = self.repository.get_by_host(host_id)

        by_name = {}
        expected_names = {item["description"] for item in expected}

        for trigger in existing:
            name = trigger.get("description")
            if name not in expected_names:
                continue
            if name in by_name:
                raise RuntimeError(
                    "Duplicate Trigger description on Host %s: %s"
                    % (host_id, name)
                )
            by_name[name] = trigger

        created = 0
        updated = 0
        unchanged = 0

        for item in expected:
            current = by_name.get(item["description"])
            if current is None:
                self.repository.create(
                    item["description"],
                    item["expression"],
                    item["priority"],
                    item["status"],
                    tracker=tracker,
                    host_id=host_id,
                )
                created += 1
                continue

            fields = {}
            if normalize_expression(current.get("expression", "")) != normalize_expression(
                item["expression"]
            ):
                fields["expression"] = item["expression"]

            if str(current.get("priority")) != str(item["priority"]):
                fields["priority"] = item["priority"]

            if str(current.get("status")) != str(item["status"]):
                fields["status"] = item["status"]

            if fields:
                self.repository.update(current["triggerid"], fields)
                updated += 1
            else:
                unchanged += 1

        return {
            "created": created,
            "unchanged": unchanged,
            "updated": updated,
            "mismatched": 0,
            "total": len(expected),
        }

