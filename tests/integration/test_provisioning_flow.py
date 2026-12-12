"""
مسئولیت: آزمون یکپارچگی چرخه کامل Provisioning خودرو.
وظایف:
- اجرای زنجیره واقعی سرویس‌های Application برای یک خودرو
- بررسی تولید مشخصات شبکه و آماده‌سازی Host
- بررسی پیکربندی NVR و سه دوربین
- بررسی ایجاد چهار Health Trapper Item
- بررسی تطبیق و ایجاد Triggerهای تعریف‌شده
وابستگی‌ها: سرویس‌های Provisioning و Repositoryهای شبیه‌سازی‌شده.
محدودیت: هیچ ارتباط واقعی با Zabbix یا تجهیزات برقرار نمی‌کند.
"""

import unittest
from pathlib import Path

from application.provisioning.service import VehicleProvisioningService
from application.provisioning.vehicle_service import VehicleService
from application.provisioning.equipment_service import EquipmentService
from application.provisioning.triggers import TriggerService
from application.provisioning.health_items import HealthItemService


PROJECT_ROOT = Path(__file__).resolve().parents[2]


class FakeHostRepository:
    """شبیه‌سازی عملیات Host و Interface."""

    def __init__(self):
        self.host_calls = []
        self.finalize_calls = []
        self.nvr_interface_calls = []
        self.camera_interface_calls = []
        self.ip_scan_calls = []

    def validate_vehicle_host_configuration(self):
        return True

    def check_vehicle_ip_conflicts(self, ip_addresses):
        addresses = list(ip_addresses)
        self.ip_scan_calls.append(addresses)
        return {
            "checked": len(addresses),
            "conflicts": [],
        }

    def create_staged_vehicle_host(self, vehicle_id, router_ip, run_id):
        self.host_calls.append((str(vehicle_id), router_ip, run_id))
        return "10648"

    def finalize_staged_vehicle_host(self, vehicle_id, host_id, run_id):
        self.finalize_calls.append(
            (str(vehicle_id), str(host_id), run_id)
        )
        return {"finalized": True}

    def get_or_create_agent_interface(self, host_id, ip_address, tracker=None):
        self.nvr_interface_calls.append((str(host_id), ip_address))
        return "20001"

    def get_agent_interface(self, host_id):
        self.camera_interface_calls.append(str(host_id))
        return "20000"


class FakeItemRepository:
    """شبیه‌سازی ساخت Itemهای معمولی و Trapper."""

    def __init__(self):
        self.normal_items = []
        self.icmp_items = []
        self.trapper_items = []

    def ensure_item(self, **kwargs):
        self.normal_items.append(kwargs)
        return "item-%d" % len(self.normal_items)

    def ensure_icmp_item(self, **kwargs):
        self.icmp_items.append(kwargs)
        return "icmp-%d" % len(self.icmp_items)

    def ensure_trapper_item(self, **kwargs):
        self.trapper_items.append(kwargs)
        return "trapper-%d" % len(self.trapper_items), True


class FakeTriggerRepository:
    """شبیه‌سازی دریافت، ایجاد و به‌روزرسانی Trigger."""

    def __init__(self):
        self.created = []
        self.updated = []
        self.existing = []

    def get_by_host(self, host_id):
        return list(self.existing)

    def create(
        self, description, expression, priority, status,
        tracker=None, host_id=None
    ):
        self.created.append({
            "description": description,
            "expression": expression,
            "priority": priority,
            "status": status,
        })
        return "trigger-%d" % len(self.created)

    def update(self, trigger_id, fields):
        self.updated.append((trigger_id, fields))
        return trigger_id


class ProvisioningFlowIntegrationTests(unittest.TestCase):

    def test_complete_vehicle_provisioning_flow(self):
        host_repository = FakeHostRepository()
        item_repository = FakeItemRepository()
        trigger_repository = FakeTriggerRepository()

        vehicle_service = VehicleService(
            host_repository=host_repository
        )

        equipment_service = EquipmentService(
            host_repository=host_repository,
            item_repository=item_repository,
            config={
                "monitoring": {
                    "history": "30d",
                    "icmp_interval": "1m",
                    "icmp_packets": 10,
                    "service_interval": "60s",
                },
                "camera": {
                    "snapshot_interval": "60s",
                    "history": "30d",
                },
            },
        )

        trigger_service = TriggerService(
            repository=trigger_repository,
            config_path=PROJECT_ROOT / "config" / "triggers.example.json",
        )

        health_service = HealthItemService(
            repository=item_repository
        )

        provisioning = VehicleProvisioningService(
            vehicle_service=vehicle_service,
            equipment_service=equipment_service,
            trigger_service=trigger_service,
            health_item_service=health_service,
        )

        result = provisioning.provision_vehicle("1050")

        # نتیجه کلی و شناسه Host
        self.assertTrue(result.success, result.error)
        self.assertEqual(result.vehicle_id, "1050")
        self.assertEqual(result.host_id, "10648")
        self.assertIsNone(result.failed_stage)

        # ترتیب و تکمیل تمام مراحل
        expected_stages = (
            "vehicle_configuration",
            "preflight",
            "host",
            "equipment",
            "triggers",
            "health_items",
            "finalize",
        )
        self.assertEqual(tuple(result.stages.keys()), expected_stages)

        for stage in expected_stages:
            self.assertEqual(
                result.stages[stage]["status"],
                "completed",
                "Stage failed: %s" % stage,
            )

        # مشخصات شبکه خودرو
        vehicle = result.stages["vehicle_configuration"]["result"]

        self.assertEqual(vehicle["vehicle_id"], "1050")
        self.assertEqual(vehicle["router_ip"], "192.168.150.1")
        self.assertEqual(vehicle["nvr_ip"], "192.168.150.205")
        self.assertEqual(
            vehicle["cameras"],
            [
                "192.168.150.208",
                "192.168.150.209",
                "192.168.150.210",
            ],
        )

        # هر پنج IP پیش از آماده‌سازی Host اسکن شده‌اند.
        self.assertEqual(
            host_repository.ip_scan_calls,
            [[
                "192.168.150.1",
                "192.168.150.205",
                "192.168.150.208",
                "192.168.150.209",
                "192.168.150.210",
            ]],
        )

        # Host فقط یک‌بار آماده شده است.
        self.assertEqual(len(host_repository.host_calls), 1)
        self.assertEqual(
            host_repository.host_calls[0][:2],
            ("1050", "192.168.150.1"),
        )
        run_id = host_repository.host_calls[0][2]
        import uuid
        self.assertEqual(str(uuid.UUID(run_id)), run_id)
        self.assertEqual(
            host_repository.finalize_calls,
            [("1050", "10648", run_id)],
        )

        # یک Interface برای NVR و Interface اصلی برای هر دوربین
        self.assertEqual(
            host_repository.nvr_interface_calls,
            [("10648", "192.168.150.205")],
        )
        self.assertEqual(
            host_repository.camera_interface_calls,
            ["10648", "10648", "10648"],
        )

        # دو Item سرویس NVR و چهار Item مربوط به ICMP
        self.assertEqual(len(item_repository.normal_items), 2)
        self.assertEqual(len(item_repository.icmp_items), 4)

        normal_keys = {
            item["key"] for item in item_repository.normal_items
        }

        expected_normal_keys = {
            "net.tcp.service[http,192.168.150.205,80]",
            "net.tcp.service[tcp,192.168.150.205,554]",
        }
        self.assertEqual(normal_keys, expected_normal_keys)

        expected_icmp_keys = {
            "icmpping[192.168.150.205,10]",
        }
        expected_icmp_keys.update(
            "icmpping[%s,10]" % camera_ip
            for camera_ip in vehicle["cameras"]
        )

        actual_icmp_keys = {
            item["key"] for item in item_repository.icmp_items
        }
        self.assertEqual(actual_icmp_keys, expected_icmp_keys)

        for item in item_repository.icmp_items:
            self.assertEqual(item["item_type"], 3)
            self.assertEqual(item["interval"], "1m")
            self.assertTrue(
                item["legacy_key"].startswith("icmpping[")
            )

        # چهار Health Trapper و سه Camera Snapshot Trapper
        self.assertEqual(len(item_repository.trapper_items), 7)

        camera_snapshot_items = [
            item for item in item_repository.trapper_items
            if item["key"].startswith("camera_snapshot_available[")
        ]
        self.assertEqual(len(camera_snapshot_items), 3)

        expected_camera_keys = {
            "camera_snapshot_available[%s]" % camera_ip
            for camera_ip in vehicle["cameras"]
        }
        self.assertEqual(
            {item["key"] for item in camera_snapshot_items},
            expected_camera_keys,
        )

        for item in camera_snapshot_items:
            self.assertEqual(item["value_type"], 3)
            self.assertNotIn("interface_id", item)
            self.assertNotIn("interval", item)

        # چهار Health Trapper Item بدون Interface
        health_items = [
            item for item in item_repository.trapper_items
            if item["key"].startswith("vehicle.health.")
        ]
        self.assertEqual(len(health_items), 4)

        health_keys = {
            item["key"] for item in health_items
        }
        self.assertEqual(
            health_keys,
            {
                "vehicle.health.status",
                "vehicle.health.problems",
                "vehicle.health.unknowns",
                "vehicle.health.disconnected",
            },
        )

        for item in item_repository.trapper_items:
            self.assertNotIn("interface_id", item)

        # تمام 9 تعریف Trigger فایل نمونه ایجاد شده‌اند.
        self.assertEqual(len(trigger_repository.created), 9)
        self.assertEqual(trigger_repository.updated, [])

        trigger_result = result.stages["triggers"]["result"]
        self.assertEqual(trigger_result["created"], 9)
        self.assertEqual(trigger_result["unchanged"], 0)
        self.assertEqual(trigger_result["updated"], 0)
        self.assertEqual(trigger_result["mismatched"], 0)
        self.assertEqual(trigger_result["total"], 9)

        # خروجی Health Itemها
        health_result = result.stages["health_items"]["result"]
        self.assertEqual(health_result, {
            "created": 4,
            "existing": 0,
        })


if __name__ == "__main__":
    unittest.main()
