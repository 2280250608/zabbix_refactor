# -*- coding: utf-8 -*-
"""
مسئولیت: مدیریت ارسال اعلان‌های معوق Reboot و Overnight.
وظایف:
- دریافت هشدارهای معوق از Repository وضعیت
- رزرو اتمیک هشدار پیش از ارسال
- ساخت پیام و استفاده از NotificationService مشترک
- ثبت موفقیت یا آزادسازی هشدار برای تلاش مجدد
وابستگی‌ها: RebootAlertStateRepository، NotificationService و قالب پیام.
محدودیت:
- به Worker متصل نیست و به‌صورت خودکار اجرا نمی‌شود.
- هیچ دسترسی مستقیمی به Zabbix یا Provider ندارد.
- تضمین ارسال دقیقاً یک‌بار توسط Provider ممکن نیست.
"""

import copy
import time

from application.notifications.models import NotificationRequest
from application.notifications.templates import reboot_alert_message


class RebootAlertNotificationDispatcher:
    ALERT_TYPES = ("reboot", "overnight")

    def __init__(
        self,
        state_repository,
        notification_service,
        clock=None,
        lease_seconds=300,
    ):
        if not callable(getattr(state_repository, "get_all", None)):
            raise TypeError("state_repository must provide get_all().")
        if not callable(getattr(state_repository, "update_vehicle", None)):
            raise TypeError("state_repository must provide update_vehicle().")
        if not callable(getattr(notification_service, "send", None)):
            raise TypeError("notification_service must provide send().")
        if (
            isinstance(lease_seconds, bool)
            or not isinstance(lease_seconds, (int, float))
            or lease_seconds <= 0
        ):
            raise ValueError("lease_seconds must be positive.")

        self.state_repository = state_repository
        self.notification_service = notification_service
        self.clock = clock or time.time
        self.lease_seconds = int(lease_seconds)

    def _claim(self, vehicle_id, alert_type):
        now = int(self.clock())
        claimed = {}

        def updater(record):
            pending = record.get("pending_alerts", {})
            if not isinstance(pending, dict):
                return record

            alert = pending.get(alert_type)
            if not isinstance(alert, dict):
                return record

            try:
                boot_timestamp = int(alert["boot_timestamp"])
                detected_at = int(alert["detected_at"])
            except (KeyError, TypeError, ValueError):
                return record

            status = alert.get("status", "pending")
            if status == "sending":
                try:
                    sending_at = int(alert.get("sending_at", 0))
                except (TypeError, ValueError):
                    sending_at = 0

                if now - sending_at < self.lease_seconds:
                    return record

            elif status not in ("pending", None):
                return record

            updated_alert = copy.deepcopy(alert)
            updated_alert["status"] = "sending"
            updated_alert["sending_at"] = now
            updated_alert["attempts"] = int(
                updated_alert.get("attempts", 0)
            ) + 1
            pending[alert_type] = updated_alert
            record["pending_alerts"] = pending

            claimed.update({
                "boot_timestamp": boot_timestamp,
                "detected_at": detected_at,
                "attempts": updated_alert["attempts"],
            })
            return record

        self.state_repository.update_vehicle(vehicle_id, updater)
        return claimed or None

    def _release(self, vehicle_id, alert_type, boot_timestamp, error_type):
        def updater(record):
            pending = record.get("pending_alerts", {})
            alert = pending.get(alert_type) if isinstance(pending, dict) else None

            if (
                isinstance(alert, dict)
                and str(alert.get("boot_timestamp")) == str(boot_timestamp)
            ):
                alert["status"] = "pending"
                alert.pop("sending_at", None)
                if error_type:
                    alert["last_error_type"] = str(error_type)
                pending[alert_type] = alert
                record["pending_alerts"] = pending

            return record

        self.state_repository.update_vehicle(vehicle_id, updater)

    def _complete(self, vehicle_id, alert_type, boot_timestamp):
        marker = "last_{}_alert_boot".format(alert_type)

        def updater(record):
            pending = record.get("pending_alerts", {})
            alert = pending.get(alert_type) if isinstance(pending, dict) else None

            if (
                not isinstance(alert, dict)
                or str(alert.get("boot_timestamp")) != str(boot_timestamp)
            ):
                return record

            record[marker] = boot_timestamp
            pending.pop(alert_type, None)
            record["pending_alerts"] = pending
            return record

        self.state_repository.update_vehicle(vehicle_id, updater)

    def dispatch_pending(self):
        state = self.state_repository.get_all()
        vehicles = state.get("vehicles", {})
        if not isinstance(vehicles, dict):
            raise ValueError("Stored vehicles state must be a dictionary.")

        summary = {
            "pending_found": 0,
            "claimed": 0,
            "sent": 0,
            "failed": 0,
            "skipped": 0,
            "results": [],
        }

        for vehicle_id, record in vehicles.items():
            if not isinstance(record, dict):
                continue

            pending = record.get("pending_alerts", {})
            if not isinstance(pending, dict):
                continue

            for alert_type in self.ALERT_TYPES:
                if alert_type not in pending:
                    continue

                summary["pending_found"] += 1
                claim = self._claim(vehicle_id, alert_type)
                if claim is None:
                    summary["skipped"] += 1
                    continue

                summary["claimed"] += 1
                notification_id = "{}-{}-{}".format(
                    alert_type, vehicle_id, claim["boot_timestamp"]
                )

                try:
                    message = reboot_alert_message(
                        vehicle_id=vehicle_id,
                        alert_type=alert_type,
                        detected_at=claim["detected_at"],
                        boot_timestamp=claim["boot_timestamp"],
                    )
                    request = NotificationRequest(
                        vehicle_id=str(vehicle_id),
                        message=message,
                        problem_count=0,
                        notification_type=alert_type,
                        notification_id=notification_id,
                    )
                    result = self.notification_service.send(request)
                except Exception as exc:
                    self._release(
                        vehicle_id,
                        alert_type,
                        claim["boot_timestamp"],
                        type(exc).__name__,
                    )
                    summary["failed"] += 1
                    summary["results"].append({
                        "vehicle_id": str(vehicle_id),
                        "alert_type": alert_type,
                        "success": False,
                        "error_type": type(exc).__name__,
                    })
                    continue

                if result.success and result.sent:
                    self._complete(
                        vehicle_id, alert_type, claim["boot_timestamp"]
                    )
                    summary["sent"] += 1
                    summary["results"].append({
                        "vehicle_id": str(vehicle_id),
                        "alert_type": alert_type,
                        "success": True,
                        "sent": True,
                        "notification_id": notification_id,
                    })
                else:
                    self._release(
                        vehicle_id,
                        alert_type,
                        claim["boot_timestamp"],
                        result.error_type or "NotificationNotSent",
                    )
                    summary["failed"] += 1
                    summary["results"].append({
                        "vehicle_id": str(vehicle_id),
                        "alert_type": alert_type,
                        "success": False,
                        "sent": False,
                        "error_type": result.error_type,
                    })

        return summary
