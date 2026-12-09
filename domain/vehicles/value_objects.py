"""
مسئولیت: تعریف مقادیر مستقل و قواعد پایه شبکه خودرو.
وظایف: اعتبارسنجی شناسه خودرو و تولید IP تجهیزات مطابق قرارداد شبکه.
وابستگی‌ها: فقط کتابخانه استاندارد Python.
محدودیت: این ماژول هیچ ارتباطی با Zabbix یا شبکه برقرار نمی‌کند.
"""

from dataclasses import dataclass


@dataclass(frozen=True)
class VehicleNetworkConfig:
    vehicle_id: str
    router_ip: str
    nvr_ip: str
    cameras: tuple

    @classmethod
    def from_vehicle_id(cls, vehicle_id):
        try:
            numeric_id = int(vehicle_id)
        except (TypeError, ValueError):
            raise ValueError("Vehicle ID must be numeric.")

        octet = numeric_id - 900
        if not 1 <= octet <= 254:
            raise ValueError("Invalid vehicle ID: %s" % numeric_id)

        return cls(
            vehicle_id=str(numeric_id),
            router_ip="192.168.%s.1" % octet,
            nvr_ip="192.168.%s.205" % octet,
            cameras=(
                "192.168.%s.208" % octet,
                "192.168.%s.209" % octet,
                "192.168.%s.210" % octet,
            ),
        )

    def to_dict(self):
        return {
            "vehicle_id": self.vehicle_id,
            "router_ip": self.router_ip,
            "nvr_ip": self.nvr_ip,
            "cameras": list(self.cameras),
        }
