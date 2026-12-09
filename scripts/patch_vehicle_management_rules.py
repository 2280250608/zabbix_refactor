from pathlib import Path
from datetime import datetime
import shutil

ROOT = Path(__file__).resolve().parents[1]
SUFFIX = datetime.now().strftime("%Y%m%d-%H%M%S")

management_path = ROOT / "application/vehicles/management_service.py"
provisioning_path = ROOT / "application/provisioning/service.py"

for path in (management_path, provisioning_path):
    if not path.is_file():
        raise RuntimeError("File not found: %s" % path)

    backup = path.with_name(path.name + ".bak-management-rules-" + SUFFIX)
    shutil.copy2(str(path), str(backup))
    print("BACKUP:", backup)


# ---------------------------------------------------------
# 1. فهرست: همه خودروها؛ گزارش: فقط خودروهای فعال
# ---------------------------------------------------------
source = management_path.read_text(encoding="utf-8")

start = source.index("    def get_vehicle_report(self):")
end = source.index("    def add_vehicle(self, vehicle_id):", start)

report_method = '''    def get_vehicle_report(self):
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

'''

source = source[:start] + report_method + source[end:]
management_path.write_text(source, encoding="utf-8")
print("PATCHED: management report filters disabled Hosts")


# ---------------------------------------------------------
# 2. Preflight: همه سرویس‌های ضروری پیش از ساخت Host
# ---------------------------------------------------------
source = provisioning_path.read_text(encoding="utf-8")

new_preflight = '''    def _preflight(self, vehicle):
        required_services = (
            ("VehicleService", self.vehicle_service, "validate_host_configuration"),
            ("EquipmentService", self.equipment_service, "validate_configuration"),
            ("TriggerService", self.trigger_service, "validate"),
            ("HealthItemService", self.health_item_service, "configure"),
        )

        for service_name, service, method_name in required_services:
            method = getattr(service, method_name, None) if service else None
            if not callable(method):
                raise RuntimeError(
                    "%s is not configured correctly for provisioning."
                    % service_name
                )

        self.vehicle_service.validate_host_configuration()
        self.equipment_service.validate_configuration()
        self.trigger_service.validate(vehicle)

        return {"validated": True}
'''

if new_preflight in source:
    print("SKIP: provisioning preflight already updated")
else:
    old_preflight = '''    def _preflight(self, vehicle):
        if self.equipment_service is None:
            raise RuntimeError(
                "EquipmentService must be configured with Monitoring settings."
            )

        self.vehicle_service.validate_host_configuration()
        self.equipment_service.validate_configuration()
        self.trigger_service.validate(vehicle)

        return {"validated": True}
'''
    if old_preflight not in source:
        raise RuntimeError(
            "Preflight block did not match. Provisioning file not modified."
        )

    source = source.replace(old_preflight, new_preflight, 1)
    provisioning_path.write_text(source, encoding="utf-8")
    print("PATCHED: provisioning preflight checks all required services")


print("PASS: Vehicle management rules updated.")
