"""سرویس فقط‌خواندنی اطلاعات ناوگان و جزئیات خودرو."""

import time

from application.fleet.overview import build_fleet_overview
from application.fleet.presenters.vehicle_presenter import (
    present_vehicle_health,
)


class FleetService:
    def __init__(self, host_repository, health_service, clock=None):
        self.host_repository = host_repository
        self.health_service = health_service
        self.clock = clock or time.time

    def _build_vehicle(self, host):
        host_id = str(host["hostid"])
        raw_health = self.health_service.evaluate_vehicle(host_id)

        problems = raw_health.get("problems") or []
        unknowns = raw_health.get("unknowns") or []

        presented = present_vehicle_health(raw_health)

        return {
            "schema_version": presented["schema_version"],
            "vehicle_id": str(host["host"]),
            "host_id": host_id,
            "name": host.get("name") or "",
            "host_enabled": str(host.get("status", "0")) == "0",
            "health": presented["health"],
            "problems_count": len(problems),
            "unknowns_count": len(unknowns),
            "disconnected_count": int(
                raw_health.get("disconnected_count", 0) or 0
            ),
            "equipment": presented["equipment"],
        }

    def get_vehicle(self, vehicle_id):
        """دریافت جزئیات یک خودرو با شناسه فنی دقیق."""
        vehicle_id = str(vehicle_id).strip()
        if not vehicle_id.isdigit():
            raise ValueError("Invalid vehicle ID.")

        host = self.host_repository.get_by_name(vehicle_id)
        if host is None:
            return None

        return self._build_vehicle(host)

    def get_fleet(self):
        hosts = self.host_repository.get_active_vehicle_hosts()
        vehicles = [
            self._build_vehicle(host)
            for host in hosts
        ]
        return build_fleet_overview(vehicles, self.clock())
