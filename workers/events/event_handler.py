# -*- coding: utf-8 -*-
"""
مسئولیت: اجرای دوره‌ای پردازش هشدارهای Reboot و Overnight ناوگان.

وظایف:
- اجرای فوری یک چرخه از RebootAlertService
- اجرای چرخه‌ها با فاصله زمانی قابل تنظیم
- ثبت خلاصه نتایج چرخه‌ها در Logger
- مدیریت خطاهای هر چرخه و ادامه اجرای Worker
- توقف کنترل‌شده با threading.Event

وابستگی‌ها:
- application.alerts.reboot_service.RebootAlertService
- کتابخانه استاندارد logging و threading

محدودیت‌ها:
- منطق تشخیص هشدار در این فایل پیاده‌سازی نمی‌شود.
- در حالت پیش‌فرض هیچ اعلانی ارسال نمی‌شود.
- فقط در صورت تزریق صریح Dispatcher، ارسال هشدارهای معوق اجرا می‌شود.
- تأیید Event و نوشتن در Zabbix انجام نمی‌شود.
- ذخیره وضعیت محلی بر عهده Repository مشترک RebootAlertService و Dispatcher است.
- این Worker مستقل از Worker سلامت اجرا می‌شود.
"""

import logging
import threading

from application.alerts.reboot_service import RebootAlertService


class RebootAlertWorker:
    """اجرای دوره‌ای سرویس تشخیص هشدارهای Reboot و Overnight."""

    def __init__(
        self,
        service=None,
        interval_seconds=30,
        stop_event=None,
        dispatcher=None,
    ):
        if isinstance(interval_seconds, bool) or not isinstance(
            interval_seconds, (int, float)
        ):
            raise TypeError("interval_seconds must be a number")

        if interval_seconds <= 0:
            raise ValueError("interval_seconds must be greater than zero")

        self.service = service or RebootAlertService()

        if dispatcher is not None and not callable(
            getattr(dispatcher, "dispatch_pending", None)
        ):
            raise TypeError("dispatcher must provide dispatch_pending().")

        self.dispatcher = dispatcher
        self.interval_seconds = float(interval_seconds)
        self.stop_event = stop_event or threading.Event()
        self.logger = logging.getLogger(
            "fleet_monitoring.events.reboot_alert_worker"
        )

    def run_once(self):
        """یک چرخه تشخیص هشدار را اجرا و خلاصه نتیجه را برمی‌گرداند."""
        result = self.service.run_once()

        if not isinstance(result, dict):
            raise TypeError("RebootAlertService must return a dictionary")

        self.logger.info(
            "Reboot alert cycle completed: vehicles=%s detected=%s "
            "pending=%s active_problems=%s",
            result.get("vehicle_count", 0),
            result.get("detected_count", 0),
            result.get("pending_count", 0),
            result.get("active_problem_count", 0),
        )

        if self.dispatcher is not None:
            dispatch_result = self.dispatcher.dispatch_pending()
            self.logger.info(
                "Pending notification dispatch completed: "
                "found=%s claimed=%s sent=%s failed=%s",
                dispatch_result.get("pending_found", 0),
                dispatch_result.get("claimed", 0),
                dispatch_result.get("sent", 0),
                dispatch_result.get("failed", 0),
            )

        return result

    def run_forever(self):
        """
        چرخه اول را فوراً اجرا می‌کند و سپس با فاصله تعیین‌شده ادامه می‌دهد.

        خطای یک چرخه باعث توقف دائمی Worker نمی‌شود.
        """
        self.logger.info(
            "Reboot alert worker started: interval=%s seconds",
            self.interval_seconds,
        )

        while not self.stop_event.is_set():
            try:
                self.run_once()
            except Exception:
                self.logger.exception(
                    "Reboot alert cycle failed; worker will continue"
                )

            if self.stop_event.wait(self.interval_seconds):
                break

        self.logger.info("Reboot alert worker stopped")

    def stop(self):
        """درخواست توقف کنترل‌شده Worker."""
        self.stop_event.set()
