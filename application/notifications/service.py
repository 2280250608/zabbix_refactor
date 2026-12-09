"""
مسئولیت: هماهنگی چرخه ارسال اعلان خودرو.

وظایف:
- دریافت درخواست معتبر اعلان
- جلوگیری از ارسال پیام در صورت نبود مشکل
- فراخوانی ارائه‌دهنده تزریق‌شده
- تولید نتیجه یکپارچه موفق یا ناموفق
- ثبت بهترین‌تلاش نتیجه در Audit

وابستگی‌ها:
- مدل‌های NotificationRequest و NotificationResult
- قرارداد NotificationProvider
- رابط NotificationAudit

محدودیت‌ها:
- این سرویس تنظیمات یا Secret ارائه‌دهنده را مدیریت نمی‌کند.
- ارسال فقط با فراخوانی صریح send انجام می‌شود.
- خطای Audit نتیجه ارسال را تغییر نمی‌دهد.
- این سرویس مسئول بازیابی مشکلات از Zabbix یا قالب‌بندی پیام نیست.
"""

import logging

from application.notifications.models import (
    NotificationRequest,
    NotificationResult,
)


logger = logging.getLogger("fleet_monitoring.notifications")


class NotificationService:
    def __init__(self, provider, audit=None):
        if not callable(getattr(provider, "send_message", None)):
            raise TypeError("provider must implement send_message.")

        provider_name = getattr(provider, "name", None)
        if not isinstance(provider_name, str) or not provider_name.strip():
            raise ValueError("provider must expose a non-empty name.")

        if audit is not None and not callable(getattr(audit, "record", None)):
            raise TypeError("audit must implement record.")

        self.provider = provider
        self.audit = audit

    def _record_audit(self, request, actor, status, sent, error_type=None):
        if self.audit is None:
            return

        try:
            self.audit.record(
                vehicle_id=request.vehicle_id,
                provider=self.provider.name,
                problem_count=request.problem_count,
                status=status,
                sent=sent,
                actor=actor,
                error_type=error_type,
                notification_type=request.notification_type,
                notification_id=request.notification_id,
            )
        except Exception:
            # خرابی Audit نباید نتیجه ارسال اعلان را تغییر دهد.
            pass

    def record_lookup_failure(self, vehicle_id, actor=None, error_type=None):
        """ثبت ناموفق‌بودن مرحله بازیابی مشکلات، بدون ارسال پیام."""
        if self.audit is None:
            return

        try:
            self.audit.record(
                vehicle_id=str(vehicle_id),
                provider=self.provider.name,
                problem_count=0,
                status="failed",
                sent=False,
                actor=actor,
                error_type=error_type or "ProblemLookupError",
                notification_type="vehicle_problems",
            )
        except Exception:
            # خطای Audit نباید خطای اصلی بازیابی را بپوشاند.
            pass

    def send(self, request, actor=None):
        if not isinstance(request, NotificationRequest):
            raise TypeError("request must be a NotificationRequest.")

        if (
            request.problem_count == 0
            and request.notification_type == "vehicle_problems"
        ):
            result = NotificationResult(
                success=True,
                sent=False,
                problem_count=0,
                provider=self.provider.name,
            )
            self._record_audit(
                request, actor, "success", False
            )
            return result

        try:
            message_id = self.provider.send_message(request.message)
            result = NotificationResult(
                success=True,
                sent=True,
                problem_count=request.problem_count,
                provider=self.provider.name,
                message_id=(
                    str(message_id) if message_id is not None else None
                ),
            )
            self._record_audit(
                request, actor, "success", True
            )
            return result

        except Exception as exc:
            error_type = type(exc).__name__

            # فقط فراداده غیرمحرمانه ثبت می‌شود؛ متن پیام و جزئیات اتصال ممنوع‌اند.
            logger.warning(
                "Notification delivery failed",
                extra={
                    "vehicle_id": str(request.vehicle_id),
                    "provider": self.provider.name,
                    "error_type": error_type,
                    "failure_kind": getattr(
                        exc, "failure_kind", "provider_error"
                    ),
                    "http_status": getattr(exc, "http_status", None),
                    "provider_error_code": getattr(
                        exc, "provider_error_code", None
                    ),
                },
            )

            result = NotificationResult(
                success=False,
                sent=False,
                problem_count=request.problem_count,
                provider=self.provider.name,
                error_type=error_type,
            )
            self._record_audit(
                request, actor, "failed", False, error_type
            )
            return result
