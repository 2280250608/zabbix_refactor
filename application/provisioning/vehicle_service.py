"""
مسئولیت: آماده‌سازی Host مربوط به یک خودرو.
وظایف: تولید مشخصات شبکه خودرو و ایجاد یا استفاده مجدد از Host.
وابستگی‌ها: VehicleNetworkConfig و HostRepository.
محدودیت: Host موجود در این مرحله فقط استفاده مجدد می‌شود؛ Drift آن اصلاح نمی‌شود.
"""

from domain.vehicles.value_objects import VehicleNetworkConfig
from infrastructure.zabbix.repositories.host_repository import HostRepository


class VehicleService:
    def __init__(self, host_repository=None):
        self.host_repository = host_repository or HostRepository()

    def build_vehicle_config(self, vehicle_id):
        return VehicleNetworkConfig.from_vehicle_id(vehicle_id).to_dict()

    def validate_host_configuration(self):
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


    def validate_vehicle_network(self, vehicle):
        """
        بررسی تداخل پنج IP خودرو با تمام Interfaceهای Zabbix.
        این مرحله فقط خواندنی است.
        """
        if not isinstance(vehicle, dict):
            raise ValueError("Vehicle configuration must be a dictionary.")

        router_ip = vehicle.get("router_ip")
        nvr_ip = vehicle.get("nvr_ip")
        cameras = vehicle.get("cameras")

        if not isinstance(cameras, (list, tuple)) or len(cameras) != 3:
            raise ValueError(
                "Vehicle must have exactly three camera IP addresses."
            )

        ip_addresses = [router_ip, nvr_ip] + list(cameras)

        checker = getattr(
            self.host_repository,
            "check_vehicle_ip_conflicts",
            None,
        )
        if not callable(checker):
            raise RuntimeError(
                "Host repository does not support vehicle IP conflict scanning."
            )

        return checker(ip_addresses)

    def ensure_host(self, vehicle, run_id):
        return self.host_repository.create_staged_vehicle_host(
            vehicle["vehicle_id"],
            vehicle["router_ip"],
            run_id,
        )

    def finalize_host(self, vehicle, host_id, run_id):
        return self.host_repository.finalize_staged_vehicle_host(
            vehicle["vehicle_id"],
            host_id,
            run_id,
        )


    def verify_staged_host_for_rollback(self, vehicle, host_id, run_id):
        return self.host_repository.verify_staged_host_for_rollback(
            vehicle["vehicle_id"], host_id, run_id
        )
