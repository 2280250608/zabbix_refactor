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


def build_triggers(vehicle):
    cameras = vehicle.get("cameras", [])
    if len(cameras) != 3:
        raise ValueError("Exactly three camera IP addresses are required.")

    replacements = {
        "{host}": str(vehicle["vehicle_id"]),
        "{nvr_ip}": str(vehicle["nvr_ip"]),
        "{camera1_ip}": str(cameras[0]),
        "{camera2_ip}": str(cameras[1]),
        "{camera3_ip}": str(cameras[2]),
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
    def __init__(self, repository=None, config_path=None, definitions=None):
        self.repository = repository or TriggerRepository()
        self.config_path = config_path
        self.definitions = definitions

    def _definitions(self):
        if self.definitions is not None:
            return self.definitions
        return load_trigger_definitions(self.config_path)

    def validate(self, vehicle):
        """تعریف Triggerها و Placeholderها را بدون تغییر Zabbix بررسی می‌کند."""
        vehicle_data = dict(vehicle)
        vehicle_data["_trigger_definitions"] = self._definitions()
        return build_triggers(vehicle_data)

    def configure(self, host_id, vehicle, tracker=None):
        expected = self.validate(vehicle)
        existing = self.repository.get_by_host(host_id)

        expected_names = {item["description"] for item in expected}
        conflicts = [
            trigger for trigger in existing
            if trigger.get("description") in expected_names
        ]

        if conflicts:
            names = sorted({
                str(trigger.get("description"))
                for trigger in conflicts
            })
            raise RuntimeError(
                "Trigger provisioning conflict; descriptions already exist: %s"
                % ", ".join(names)
            )

        created = 0
        for item in expected:
            self.repository.create(
                item["description"],
                item["expression"],
                item["priority"],
                item["status"],
                tracker=tracker,
                host_id=host_id,
            )
            created += 1

        return {
            "created": created,
            "unchanged": 0,
            "updated": 0,
            "mismatched": 0,
            "total": len(expected),
        }
