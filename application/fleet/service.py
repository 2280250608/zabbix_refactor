"""سرویس فقط‌خواندنی اطلاعات ناوگان و جزئیات خودرو."""

import logging
import time
from time import perf_counter

from application.fleet.overview import build_fleet_overview
from application.fleet.presenters.vehicle_presenter import (
    present_vehicle_health,
)
from infrastructure.zabbix.request_metrics import collect_api_metrics


logger = logging.getLogger("fleet_monitoring.fleet")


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

        if raw_health.get("status") == "unknown":
            reasons = " | ".join(
                str(reason) for reason in unknowns[:8]
            ) or "no_unknown_reasons"
            logger.warning(
                "fleet_unknown vehicle_id=%s host_id=%s "
                "unknowns_count=%d reasons=%s",
                host.get("host", ""),
                host_id,
                len(unknowns),
                reasons,
            )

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

    @staticmethod
    def _log_diagnostics(
        operation,
        started,
        metrics,
        host_lookup_ms,
        evaluation_times,
        result,
    ):
        elapsed_ms = (perf_counter() - started) * 1000
        methods = ",".join(
            "%s:%s" % (name, count)
            for name, count in sorted(metrics.api_methods.items())
        ) or "-"

        slowest = ",".join(
            "%s:%.1f" % (vehicle_id, duration)
            for vehicle_id, duration in sorted(
                evaluation_times,
                key=lambda item: item[1],
                reverse=True,
            )[:5]
        ) or "-"

        counts = {}
        vehicle_count = len(evaluation_times)
        if isinstance(result, dict):
            if operation == "fleet":
                fleet_counts = result.get("counts") or {}
                counts = fleet_counts.get("status_distribution") or {}
                vehicle_count = fleet_counts.get("total", vehicle_count)
            else:
                status = (result.get("health") or {}).get("status")
                if status:
                    counts = {status: 1}

        logger.info(
            "fleet_diagnostics operation=%s total_ms=%.1f "
            "host_lookup_ms=%.1f api_calls=%d api_ms=%.1f "
            "api_methods=%s vehicle_count=%d vehicles_evaluated=%d "
            "vehicle_statuses=%s slowest_vehicles=%s failed=%s",
            operation,
            elapsed_ms,
            host_lookup_ms,
            metrics.api_calls,
            metrics.api_time_ms,
            methods,
            vehicle_count,
            len(evaluation_times),
            ",".join(
                "%s:%s" % (name, count)
                for name, count in sorted(counts.items())
            ) or "-",
            slowest,
            metrics.failed,
        )

    def get_vehicle(self, vehicle_id):
        """دریافت جزئیات خودرو همراه با اندازه‌گیری سربار درخواست."""
        vehicle_id = str(vehicle_id).strip()
        if not vehicle_id.isdigit():
            raise ValueError("Invalid vehicle ID.")

        started = perf_counter()
        host_lookup_ms = 0.0
        evaluation_times = []
        result = None

        with collect_api_metrics() as metrics:
            try:
                lookup_started = perf_counter()
                host = self.host_repository.get_by_name(vehicle_id)
                host_lookup_ms = (perf_counter() - lookup_started) * 1000

                if host is not None:
                    evaluation_started = perf_counter()
                    result = self._build_vehicle(host)
                    evaluation_times.append((
                        vehicle_id,
                        (perf_counter() - evaluation_started) * 1000,
                    ))

                return result
            except Exception:
                metrics.failed = True
                raise
            finally:
                self._log_diagnostics(
                    "vehicle",
                    started,
                    metrics,
                    host_lookup_ms,
                    evaluation_times,
                    result,
                )

    def get_fleet(self):
        """دریافت ناوگان همراه با اندازه‌گیری زمان هر ارزیابی."""
        started = perf_counter()
        host_lookup_ms = 0.0
        evaluation_times = []
        result = None

        with collect_api_metrics() as metrics:
            try:
                lookup_started = perf_counter()
                hosts = self.host_repository.get_active_vehicle_hosts()
                host_lookup_ms = (perf_counter() - lookup_started) * 1000

                vehicles = []
                for host in hosts:
                    evaluation_started = perf_counter()
                    vehicle = self._build_vehicle(host)
                    evaluation_times.append((
                        str(host.get("host", host.get("hostid", "-"))),
                        (perf_counter() - evaluation_started) * 1000,
                    ))
                    vehicles.append(vehicle)

                result = build_fleet_overview(vehicles, self.clock())
                return result
            except Exception:
                metrics.failed = True
                raise
            finally:
                self._log_diagnostics(
                    "fleet",
                    started,
                    metrics,
                    host_lookup_ms,
                    evaluation_times,
                    result,
                )
