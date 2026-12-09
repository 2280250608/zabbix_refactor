"""
مسئولیت: هماهنگی بازیابی مشکلات خودرو و ارسال گزارش اعلان.

وظایف:
- دریافت مشکلات فعال از VehicleProblemService
- تولید پیام با قالب مشترک اعلان
- ساخت NotificationRequest
- تحویل درخواست به NotificationService
- انتقال اطلاعات عامل درخواست برای ثبت Audit

وابستگی‌ها:
- VehicleProblemService
- NotificationService
- NotificationRequest
- vehicle_problems_message

محدودیت‌ها:
- هیچ ارتباط مستقیمی با Zabbix یا Provider ندارد.
- تنظیمات و Secret ارائه‌دهنده را مدیریت نمی‌کند.
- ارسال فقط از طریق فراخوانی صریح send_vehicle_problems انجام می‌شود.
"""

from application.notifications.models import NotificationRequest
from application.notifications.templates import vehicle_problems_message


class VehicleNotificationService:
    def __init__(self, problem_service, notification_service):
        if not callable(getattr(problem_service, "get_active_problems", None)):
            raise TypeError("problem_service must implement get_active_problems.")

        if not callable(getattr(notification_service, "send", None)):
            raise TypeError("notification_service must implement send.")

        self.problem_service = problem_service
        self.notification_service = notification_service

    def send_vehicle_problems(self, vehicle_id, actor=None):
        """گزارش مشکلات خودرو را آماده کرده و به سرویس ارسال تحویل می‌دهد."""
        vehicle_id = str(vehicle_id).strip()

        if not vehicle_id.isdigit():
            raise ValueError("شناسه خودرو معتبر نیست.")

        try:
            problems = self.problem_service.get_active_problems(vehicle_id)
        except Exception as exc:
            record_failure = getattr(
                self.notification_service,
                "record_lookup_failure",
                None,
            )
            if callable(record_failure):
                record_failure(
                    vehicle_id,
                    actor=actor,
                    error_type=type(exc).__name__,
                )
            raise

        if not isinstance(problems, list):
            raise RuntimeError("فهرست مشکلات فعال خودرو معتبر نیست.")

        message = vehicle_problems_message(vehicle_id, problems)

        request = NotificationRequest(
            vehicle_id=vehicle_id,
            message=message,
            problem_count=len(problems),
        )

        return self.notification_service.send(request, actor=actor)
