"""
مسئولیت: اجرای دوره‌ای Health برای خودروهای ثبت‌شده در Zabbix.
وظایف:
- دریافت پویای خودروهای فعال از Host Group
- ارزیابی فقط‌خواندنی به‌صورت پیش‌فرض
- ارسال Trapper فقط با درخواست صریح send=True
- ثبت نتیجه و خطای مستقل هر خودرو
وابستگی‌ها: HealthRunner، HostRepository و Logging مشترک.
محدودیت:
- فقط Hostهای فعال با نام فنی عددی پردازش می‌شوند.
- حالت پیش‌فرض هیچ داده‌ای در Zabbix نمی‌نویسد.
"""

import logging

from application.health.runner import HealthRunner
from infrastructure.logging.setup import setup_logging
from infrastructure.zabbix.repositories.host_repository import HostRepository


class PeriodicHealthWorker:
    def __init__(self, runner=None, host_repository=None):
        setup_logging()
        self.logger = logging.getLogger("fleet_monitoring.health.worker")
        self.runner = runner or HealthRunner()
        self.host_repository = host_repository or HostRepository()

    def run_once(self, vehicle_ids=None, send=False):
        if vehicle_ids is None:
            vehicle_ids = self.host_repository.get_active_vehicle_ids()

        vehicle_ids = list(vehicle_ids)
        mode = "send" if send else "read-only"

        self.logger.info(
            "Health cycle started; active vehicles=%d mode=%s",
            len(vehicle_ids),
            mode,
        )

        results = []

        for vehicle_id in vehicle_ids:
            try:
                if send:
                    result = self.runner.process_vehicle(vehicle_id)
                else:
                    result = self.runner.evaluate_vehicle_read_only(
                        vehicle_id
                    )

                results.append(result)

                if result.get("busy"):
                    self.logger.info(
                        "Vehicle %s skipped; another process holds its lock.",
                        vehicle_id,
                    )
                else:
                    self.logger.info(
                        "Vehicle %s evaluated; status=%s sent=%s",
                        vehicle_id,
                        result.get("result", {}).get("status", "unknown"),
                        result.get("sent", bool(send)),
                    )

            except Exception as error:
                self.logger.exception(
                    "Health processing failed for vehicle %s.",
                    vehicle_id,
                )
                results.append({
                    "busy": False,
                    "vehicle_id": str(vehicle_id),
                    "error": str(error),
                })

        failed = sum(1 for item in results if "error" in item)
        busy = sum(1 for item in results if item.get("busy"))

        self.logger.info(
            "Health cycle finished; total=%d failed=%d busy=%d mode=%s",
            len(results),
            failed,
            busy,
            mode,
        )

        return results
