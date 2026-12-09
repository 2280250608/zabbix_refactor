"""
مسئولیت: زمان‌بندی اجرای دوره‌ای Worker سلامت.
وظایف:
- خواندن فاصله ارزیابی از تنظیمات Health
- اجرای چرخه‌های متوالی با دریافت پویای خودروها
- ثبت خطاهای سطح چرخه و تلاش مجدد در چرخه بعد
- پشتیبانی از توقف فوری در زمان انتظار با stop_event
وابستگی‌ها: PeriodicHealthWorker، Health configuration و Logging.
محدودیت:
- این کلاس به‌تنهایی سرویس systemd یا زمان‌بند سیستم ایجاد نمی‌کند.
- فاصله زمانی پس از پایان هر چرخه محاسبه می‌شود.
- ارسال داده فقط با send=True فعال می‌شود.
"""

import logging
import time

from infrastructure.configuration.health import load_health_config
from infrastructure.logging.setup import setup_logging
from workers.health.periodic_worker import PeriodicHealthWorker


class HealthScheduler:
    def __init__(
        self, worker=None, config=None, sleep=time.sleep, send=False
    ):
        setup_logging()
        self.logger = logging.getLogger("fleet_monitoring.health.scheduler")
        self.config = (
            config if config is not None else load_health_config()
        )
        self.worker = worker or PeriodicHealthWorker()
        self.sleep = sleep
        self.send = bool(send)

    def run_forever(
        self,
        vehicle_ids=None,
        stop_check=None,
        stop_event=None,
    ):
        interval = int(self.config["health"]["evaluation_interval"])

        self.logger.info(
            "Health scheduler started; interval=%d seconds mode=%s",
            interval,
            "send" if self.send else "read-only",
        )

        while True:
            if stop_event is not None and stop_event.is_set():
                break
            if stop_check is not None and stop_check():
                break

            try:
                self.worker.run_once(vehicle_ids, send=self.send)
            except Exception:
                self.logger.exception(
                    "Health cycle could not be completed; retrying later."
                )

            if stop_event is not None:
                if stop_event.wait(interval):
                    break
            else:
                self.sleep(interval)

        self.logger.info("Health scheduler stopped.")
