"""
مسئولیت: مدیریت عضویت خودروها در ناوگان Zabbix.

منبع حقیقت فهرست خودروها، Host Group تنظیم‌شده در Zabbix است.
هیچ فهرست یا ذخیره‌ساز مستقلی برای خودروها ایجاد نمی‌شود.

قواعد:
- افزودن Host موجود: فقط افزودن عضویت به گروه ناوگان.
- افزودن Host جدید: اجرای Provisioning کامل پس از Preflight.
- حذف خودرو: فقط حذف عضویت از گروه ناوگان.
- گزارش: شامل تمام اعضای گروه، حتی Hostهای غیرفعال.
"""

from application.provisioning.service import VehicleProvisioningService
from application.provisioning.vehicle_service import VehicleService
from application.provisioning.equipment_service import EquipmentService
from application.provisioning.health_items import HealthItemService
from application.provisioning.triggers import TriggerService
from domain.vehicles.value_objects import VehicleNetworkConfig
from infrastructure.zabbix.repositories.host_repository import HostRepository
from infrastructure.zabbix.repositories.item_repository import ItemRepository
from infrastructure.zabbix.repositories.trigger_repository import TriggerRepository


class VehicleManagementService:
    def __init__(
        self,
        host_repository,
        fleet_service,
        provisioning_service,
    ):
        self.host_repository = host_repository
        self.fleet_service = fleet_service
        self.provisioning_service = provisioning_service

    @classmethod
    def build(cls, config, client, fleet_service):
        """
        ساخت تمام وابستگی‌ها با ZabbixClient مشترک HTTP.
        """
        host_repository = HostRepository(
            client=client,
            config=config,
        )

        item_repository = ItemRepository(
            client=client,
            config=config,
        )

        trigger_repository = TriggerRepository(
            client=client,
            config=config,
        )

        vehicle_service = VehicleService(
            host_repository=host_repository,
        )

        equipment_service = EquipmentService(
            host_repository=host_repository,
            item_repository=item_repository,
            config=config,
        )

        trigger_service = TriggerService(
            repository=trigger_repository,
            config=config,
        )

        health_item_service = HealthItemService(
            repository=item_repository,
        )

        provisioning_service = VehicleProvisioningService(
            vehicle_service=vehicle_service,
            equipment_service=equipment_service,
            trigger_service=trigger_service,
            health_item_service=health_item_service,
        )

        return cls(
            host_repository=host_repository,
            fleet_service=fleet_service,
            provisioning_service=provisioning_service,
        )

    @staticmethod
    def _normalize_vehicle_id(vehicle_id):
        value = str(vehicle_id).strip()

        if not value.isdigit():
            raise ValueError("شناسه خودرو باید عددی باشد.")

        # اعتبارسنجی محدوده و ساختار IP بدون هیچ درخواست Zabbix
        VehicleNetworkConfig.from_vehicle_id(value)

        return value

    def list_vehicles(self):
        """
        فهرست مدیریتی از عضویت‌های واقعی گروه ناوگان.
        وضعیت فعال‌بودن Host نیز جداگانه برگردانده می‌شود.
        """
        hosts = self.host_repository.get_vehicle_hosts()

        return {
            "vehicles": [
                {
                    "vehicle_id": str(host["host"]),
                    "host_id": str(host["hostid"]),
                    "name": host.get("name") or "",
                    "enabled": str(host.get("status", "0")) == "0",
                }
                for host in hosts
            ],
            "count": len(hosts),
        }

    def get_vehicle_report(self):
        """
        گزارش عملیاتی فقط برای Hostهای فعال عضو گروه ناوگان.
        Hostهای غیرفعال فقط در فهرست مدیریتی نمایش داده می‌شوند.
        """
        hosts = self.host_repository.get_vehicle_hosts()
        rows = []

        for host in hosts:
            if str(host.get("status", "0")) != "0":
                continue

            vehicle_id = str(host["host"])
            vehicle = self.fleet_service.get_vehicle(vehicle_id)

            if not isinstance(vehicle, dict):
                health = {
                    "status": "unknown",
                    "reason": "health_data_unavailable",
                }
                problems_count = 0
                unknowns_count = 0
                disconnected_count = 0
            else:
                health = vehicle.get("health") or {
                    "status": "unknown",
                    "reason": "health_data_unavailable",
                }
                problems_count = int(
                    vehicle.get("problems_count", 0) or 0
                )
                unknowns_count = int(
                    vehicle.get("unknowns_count", 0) or 0
                )
                disconnected_count = int(
                    vehicle.get("disconnected_count", 0) or 0
                )

            rows.append({
                "vehicle_id": vehicle_id,
                "host_id": str(host["hostid"]),
                "name": host.get("name") or "",
                "enabled": True,
                "status": health.get("status", "unknown"),
                "health": health,
                "problems_count": problems_count,
                "unknowns_count": unknowns_count,
                "disconnected_count": disconnected_count,
            })

        return {
            "rows": rows,
            "count": len(rows),
        }

    def add_vehicle(self, vehicle_id):
        """
        افزودن خودرو با دو مسیر:
        ۱. Host موجود: فقط عضویت گروه.
        ۲. Host جدید: Preflight و سپس Provisioning کامل.
        """
        vehicle_id = self._normalize_vehicle_id(vehicle_id)

        existing_host = self.host_repository.get_by_name(vehicle_id)

        if existing_host is not None:
            result = self.host_repository.add_vehicle_group_membership(
                vehicle_id
            )

            return {
                "success": True,
                "vehicle_id": vehicle_id,
                "host_id": str(existing_host["hostid"]),
                "mode": "existing_host",
                "membership_changed": result["changed"],
            }

        provisioning = self.provisioning_service.provision_vehicle(
            vehicle_id
        )

        if not provisioning.success:
            return {
                "success": False,
                "vehicle_id": vehicle_id,
                "host_id": provisioning.host_id,
                "mode": "provisioning",
                "failed_stage": provisioning.failed_stage,
                "error": provisioning.error,
                "stages": provisioning.stages,
            }

        # Finalize در Provisioning، Host را وارد گروه vehicles کرده است.
        return {
            "success": True,
            "vehicle_id": vehicle_id,
            "host_id": str(provisioning.host_id),
            "mode": "new_host",
            "stages": provisioning.stages,
        }

    def remove_vehicle(self, vehicle_id):
        """
        فقط عضویت گروه ناوگان را حذف می‌کند.
        Host و تاریخچه و تجهیزات آن دست‌نخورده باقی می‌مانند.
        """
        vehicle_id = self._normalize_vehicle_id(vehicle_id)

        result = self.host_repository.remove_vehicle_group_membership(
            vehicle_id
        )

        return {
            "success": True,
            "vehicle_id": vehicle_id,
            "host_id": result["host_id"],
            "membership_changed": result["changed"],
        }
