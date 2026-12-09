"""
مسئولیت: ایجاد و اعتبارسنجی Itemهای Trapper سلامت خودرو.
وظایف: تعریف چهار Health Key و اطمینان از وجود Item سازگار در Host.
وابستگی‌ها: ItemRepository.
محدودیت: Item ناسازگار اصلاح یا حذف نمی‌شود؛ عملیات در آن حالت متوقف می‌شود.
"""

from infrastructure.zabbix.repositories.item_repository import ItemRepository


HEALTH_ITEMS = (
    {
        "name": "Vehicle: Overall Health",
        "key": "vehicle.health.status",
        "value_type": 3,
        "description": (
            "Overall vehicle health: 0=Healthy, 1=Problem, "
            "2=Unknown, 3=Disconnected"
        ),
    },
    {
        "name": "Vehicle: Problems Count",
        "key": "vehicle.health.problems",
        "value_type": 3,
        "description": "Number of vehicle health problems.",
    },
    {
        "name": "Vehicle: Unknowns Count",
        "key": "vehicle.health.unknowns",
        "value_type": 3,
        "description": "Number of unknown vehicle health results.",
    },
    {
        "name": "Vehicle: Disconnected Count",
        "key": "vehicle.health.disconnected",
        "value_type": 3,
        "description": "1 when router connectivity is confirmed unavailable.",
    },
)


class HealthItemService:
    def __init__(self, repository=None):
        self.repository = repository or ItemRepository()


    def validate(self):
        """
        اعتبارسنجی ایستای تعریف آیتم‌های سلامت؛ بدون ارتباط با Zabbix.
        """
        definitions = HEALTH_ITEMS

        if not isinstance(definitions, (list, tuple)):
            raise ValueError("HEALTH_ITEMS must be a list or tuple.")

        expected_keys = {
            "vehicle.health.status",
            "vehicle.health.problems",
            "vehicle.health.unknowns",
            "vehicle.health.disconnected",
        }

        seen = set()

        for definition in definitions:
            if not isinstance(definition, dict):
                raise ValueError("Health item definition must be a dictionary.")

            key = definition.get("key_") or definition.get("key")
            if not isinstance(key, str) or not key.strip():
                raise ValueError("Health item has an invalid key.")

            key = key.strip()
            if key in seen:
                raise ValueError("Duplicate health item key: %s" % key)
            seen.add(key)

            item_type = definition.get(
                "type", definition.get("item_type", 2)
            )
            value_type = definition.get("value_type")

            try:
                item_type = int(item_type)
                value_type = int(value_type)
            except (TypeError, ValueError):
                raise ValueError(
                    "Invalid type/value_type for health item: %s" % key
                )

            if item_type != 2:
                raise ValueError(
                    "Health item must be a Zabbix trapper: %s" % key
                )

            if value_type != 3:
                raise ValueError(
                    "Health item must use numeric unsigned value type: %s" % key
                )

        if seen != expected_keys:
            missing = sorted(expected_keys - seen)
            unexpected = sorted(seen - expected_keys)
            raise ValueError(
                "Health item definitions mismatch; missing=%s unexpected=%s"
                % (missing, unexpected)
            )

        return {
            "valid": True,
            "count": len(seen),
            "keys": sorted(seen),
        }

    def configure(self, host_id, tracker=None):
        created = 0
        existing = 0

        for item in HEALTH_ITEMS:
            _, was_created = self.repository.ensure_trapper_item(
                host_id=host_id,
                name=item["name"],
                key=item["key"],
                value_type=item["value_type"],
                description=item["description"],
                history="30d",
                trends="365d",
                tracker=tracker,
            )

            if was_created:
                created += 1
            else:
                existing += 1

        return {"created": created, "existing": existing}
