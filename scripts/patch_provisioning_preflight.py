#!/usr/bin/env python3
# -*- coding: utf-8 -*-

from pathlib import Path
from datetime import datetime
import shutil
import sys


ROOT = Path(__file__).resolve().parents[1]
STAMP = datetime.now().strftime("%Y%m%d-%H%M%S")

FILES = [
    "application/provisioning/equipment_service.py",
    "application/provisioning/triggers.py",
    "application/provisioning/vehicle_service.py",
    "application/provisioning/service.py",
    "infrastructure/zabbix/repositories/host_repository.py",
    "tests/unit/test_provisioning.py",
    "tests/integration/test_provisioning_flow.py",
]


def read(relative):
    return (ROOT / relative).read_text(encoding="utf-8")


def write(relative, content):
    path = ROOT / relative
    path.write_text(content, encoding="utf-8")


def replace_once(content, old, new, description):
    count = content.count(old)
    if count != 1:
        raise RuntimeError(
            "%s: expected one match, found %s" % (description, count)
        )
    return content.replace(old, new, 1)


def main():
    originals = {name: read(name) for name in FILES}

    # 1. EquipmentService: اعتبارسنجی بدون ارتباط با Zabbix
    path = "application/provisioning/equipment_service.py"
    content = originals[path]

    marker = "    def configure_nvr(self, host_id, nvr_ip):\n"
    method = '''    @staticmethod
    def _require_nonempty_string(section, key, label):
        value = section.get(key) if isinstance(section, dict) else None
        if not isinstance(value, str) or not value.strip():
            raise ValueError(
                "Missing or invalid provisioning setting: %s.%s"
                % (label, key)
            )
        return value.strip()

    def validate_configuration(self):
        """اعتبارسنجی تنظیمات تجهیزات، بدون ایجاد Interface یا Item."""
        monitoring = self.config.get("monitoring")
        camera = self.config.get("camera")

        if not isinstance(monitoring, dict):
            raise ValueError("Missing or invalid monitoring configuration.")
        if not isinstance(camera, dict):
            raise ValueError("Missing or invalid camera configuration.")

        for key in ("history", "icmp_interval", "service_interval"):
            self._require_nonempty_string(monitoring, key, "monitoring")

        for key in ("snapshot_interval", "history"):
            self._require_nonempty_string(camera, key, "camera")

        return True

'''
    content = replace_once(content, marker, method + marker,
                           "EquipmentService insertion")
    write(path, content)

    # 2. TriggerService: بارگذاری و اعتبارسنجی کامل پیش از Provisioning
    path = "application/provisioning/triggers.py"
    content = originals[path]

    marker = "    def configure(self, host_id, vehicle):\n"
    method = '''    def validate(self, vehicle):
        """تعریف Triggerها و Placeholderها را بدون تغییر Zabbix بررسی می‌کند."""
        vehicle_data = dict(vehicle)
        vehicle_data["_trigger_definitions"] = self._definitions()
        return build_triggers(vehicle_data)

'''
    content = replace_once(content, marker, method + marker,
                           "TriggerService insertion")

    old = '''        vehicle_data = dict(vehicle)
        vehicle_data["_trigger_definitions"] = self._definitions()
        expected = build_triggers(vehicle_data)
'''
    content = replace_once(content, old,
                           "        expected = self.validate(vehicle)\n",
                           "TriggerService configure validation reuse")
    write(path, content)

    # 3. HostRepository: اعتبارسنجی SNMP و بررسی خواندنی Group و Template
    path = "infrastructure/zabbix/repositories/host_repository.py"
    content = originals[path]

    marker = "    def create_vehicle_host(self, vehicle_id, router_ip):\n"
    method = '''    def validate_vehicle_host_configuration(self):
        """
        تنظیمات ساخت Host را بررسی می‌کند.
        فقط APIهای خواندنی hostgroup.get و template.get اجرا می‌شوند.
        هیچ Secretای در خطاها یا خروجی ثبت نمی‌شود.
        """
        settings = self.config.get("zabbix")
        snmp = self.config.get("snmp")

        if not isinstance(settings, dict):
            raise RuntimeError("Missing Zabbix provisioning configuration.")
        if not isinstance(snmp, dict):
            raise RuntimeError("Missing SNMP provisioning configuration.")

        for key in ("host_group", "router_template"):
            value = settings.get(key)
            if not isinstance(value, str) or not value.strip():
                raise RuntimeError(
                    "Missing or invalid zabbix.%s." % key
                )

        required = (
            "port", "version", "security_name", "security_level",
            "auth_protocol", "priv_protocol",
            "auth_passphrase", "priv_passphrase",
        )
        missing = [key for key in required if key not in snmp]
        if missing:
            raise RuntimeError(
                "SNMP configuration is missing: %s"
                % ", ".join(missing)
            )

        try:
            port = int(snmp["port"])
            version = int(snmp["version"])
            security_level = int(snmp["security_level"])
            auth_protocol = int(snmp["auth_protocol"])
            priv_protocol = int(snmp["priv_protocol"])
        except (TypeError, ValueError):
            raise RuntimeError("Invalid numeric SNMP configuration.")

        if not 1 <= port <= 65535:
            raise RuntimeError("SNMP port must be between 1 and 65535.")
        if version != 3:
            raise RuntimeError("Only SNMP version 3 is supported.")
        if security_level not in (1, 2, 3):
            raise RuntimeError("Invalid SNMP security level.")
        if not 0 <= auth_protocol <= 5:
            raise RuntimeError("Invalid SNMP authentication protocol.")
        if not 0 <= priv_protocol <= 5:
            raise RuntimeError("Invalid SNMP privacy protocol.")

        security_name = snmp.get("security_name")
        if not isinstance(security_name, str) or not security_name.strip():
            raise RuntimeError("SNMP security_name is required.")

        auth_passphrase = snmp.get("auth_passphrase")
        priv_passphrase = snmp.get("priv_passphrase")

        if not isinstance(auth_passphrase, str):
            raise RuntimeError("Invalid SNMP authentication passphrase.")
        if not isinstance(priv_passphrase, str):
            raise RuntimeError("Invalid SNMP privacy passphrase.")

        if security_level >= 2 and not auth_passphrase:
            raise RuntimeError(
                "SNMP authentication passphrase is required."
            )
        if security_level >= 3 and not priv_passphrase:
            raise RuntimeError(
                "SNMP privacy passphrase is required."
            )

        # بررسی وجود واقعی منابع در Zabbix؛ فقط عملیات خواندنی
        self.get_host_group_id(settings["host_group"].strip())
        self.get_template_id(settings["router_template"].strip())

        return True

'''
    content = replace_once(content, marker, method + marker,
                           "HostRepository insertion")
    write(path, content)

    # 4. VehicleService: واگذاری بررسی تنظیمات Host به Repository
    path = "application/provisioning/vehicle_service.py"
    content = originals[path]

    marker = "    def ensure_host(self, vehicle):\n"
    method = '''    def validate_host_configuration(self):
        validator = getattr(
            self.host_repository,
            "validate_vehicle_host_configuration",
            None,
        )
        if not callable(validator):
            raise RuntimeError(
                "Host repository does not support provisioning preflight."
            )
        return validator()

'''
    content = replace_once(content, marker, method + marker,
                           "VehicleService insertion")
    write(path, content)

    # 5. Provisioning: اجرای Preflight قبل از هر عملیات تغییردهنده
    path = "application/provisioning/service.py"
    content = '''"""
مسئولیت: هماهنگ‌سازی Provisioning خودرو با اعتبارسنجی پیش از اجرا.

تمام تنظیمات و منابع موردنیاز پیش از ایجاد Host بررسی می‌شوند.
در صورت شکست Preflight هیچ عملیات تغییردهنده‌ای اجرا نخواهد شد.
Rollback خودکار در مراحل بعدی انجام نمی‌شود.
"""

from application.provisioning.models import ProvisioningResult
from application.provisioning.vehicle_service import VehicleService
from application.provisioning.equipment_service import EquipmentService
from application.provisioning.health_items import HealthItemService
from application.provisioning.triggers import TriggerService


class VehicleProvisioningService:
    def __init__(
        self,
        vehicle_service=None,
        equipment_service=None,
        trigger_service=None,
        health_item_service=None,
    ):
        self.vehicle_service = vehicle_service or VehicleService()
        self.equipment_service = equipment_service
        self.trigger_service = trigger_service or TriggerService()
        self.health_item_service = health_item_service or HealthItemService()

    def _preflight(self, vehicle):
        if self.equipment_service is None:
            raise RuntimeError(
                "EquipmentService must be configured with Monitoring settings."
            )

        self.vehicle_service.validate_host_configuration()
        self.equipment_service.validate_configuration()
        self.trigger_service.validate(vehicle)

        return {"validated": True}

    def provision_vehicle(self, vehicle_id):
        result = ProvisioningResult(vehicle_id=str(vehicle_id))
        stage = "vehicle_configuration"

        try:
            vehicle = self.vehicle_service.build_vehicle_config(vehicle_id)
            result.complete_stage(stage, vehicle)

            stage = "preflight"
            preflight_result = self._preflight(vehicle)
            result.complete_stage(stage, preflight_result)

            stage = "host"
            host_id = self.vehicle_service.ensure_host(vehicle)
            result.host_id = str(host_id)
            result.complete_stage(stage, {"host_id": str(host_id)})

            stage = "equipment"
            equipment_result = self.equipment_service.configure(
                host_id, vehicle
            )
            result.complete_stage(stage, equipment_result)

            stage = "triggers"
            trigger_result = self.trigger_service.configure(host_id, vehicle)
            result.complete_stage(stage, trigger_result)

            stage = "health_items"
            health_result = self.health_item_service.configure(host_id)
            result.complete_stage(stage, health_result)

            result.success = True
            return result

        except Exception as error:
            result.fail(stage, error)
            return result

    def provision_many(self, vehicle_ids):
        return [
            self.provision_vehicle(vehicle_id)
            for vehicle_id in vehicle_ids
        ]
'''
    write(path, content)

    # 6. Unit test: انتظار جدید برای شکست Preflight
    path = "tests/unit/test_provisioning.py"
    content = originals[path]

    old = '''    def test_missing_equipment_service_stops_at_equipment_stage(self):
        vehicle_service = Mock()
        vehicle_service.build_vehicle_config.return_value = dict(VEHICLE)
        vehicle_service.ensure_host.return_value = "10648"

        trigger_service = Mock()
        health_service = Mock()

        service = VehicleProvisioningService(
            vehicle_service=vehicle_service,
            trigger_service=trigger_service,
            health_item_service=health_service,
        )

        result = service.provision_vehicle("1050")

        self.assertFalse(result.success)
        self.assertEqual(result.failed_stage, "equipment")
        self.assertIn("EquipmentService", result.error)
        trigger_service.configure.assert_not_called()
        health_service.configure.assert_not_called()
'''
    new = '''    def test_missing_equipment_service_stops_before_host_creation(self):
        vehicle_service = Mock()
        vehicle_service.build_vehicle_config.return_value = dict(VEHICLE)

        trigger_service = Mock()
        health_service = Mock()

        service = VehicleProvisioningService(
            vehicle_service=vehicle_service,
            trigger_service=trigger_service,
            health_item_service=health_service,
        )

        result = service.provision_vehicle("1050")

        self.assertFalse(result.success)
        self.assertEqual(result.failed_stage, "preflight")
        self.assertIn("EquipmentService", result.error)
        vehicle_service.ensure_host.assert_not_called()
        trigger_service.configure.assert_not_called()
        health_service.configure.assert_not_called()
'''
    content = replace_once(content, old, new,
                           "unit test missing EquipmentService")

    old_stage = '''                "vehicle_configuration",
                "host",
                "equipment",
'''
    new_stage = '''                "vehicle_configuration",
                "preflight",
                "host",
                "equipment",
'''
    content = replace_once(content, old_stage, new_stage,
                           "unit test expected stage order")
    write(path, content)

    # 7. Integration fake: اعلام موفقیت اعتبارسنجی Host
    path = "tests/integration/test_provisioning_flow.py"
    content = originals[path]

    marker = '''    def create_vehicle_host(self, vehicle_id, router_ip):
'''
    method = '''    def validate_vehicle_host_configuration(self):
        return True

'''
    content = replace_once(content, marker, method + marker,
                           "integration fake host validator")

    old_stage = '''            "vehicle_configuration",
            "host",
            "equipment",
'''
    new_stage = '''            "vehicle_configuration",
            "preflight",
            "host",
            "equipment",
'''
    content = replace_once(content, old_stage, new_stage,
                           "integration expected stage order")
    write(path, content)

    # همه فایل‌ها پیش از تغییر اعتبارسنجی شدند؛ اکنون پشتیبان تهیه می‌شود.
    for name in FILES:
        path = ROOT / name
        backup = path.with_name(path.name + ".bak-preflight-" + STAMP)
        shutil.copy2(path, backup)

    print("PASS: Provisioning preflight patch applied.")
    print("Backup suffix: .bak-preflight-" + STAMP)
    print("Changed files:")
    for name in FILES:
        print(" - " + name)


if __name__ == "__main__":
    try:
        main()
    except Exception as exc:
        print("ERROR: Patch was not completed: %s" % exc)
        sys.exit(1)
