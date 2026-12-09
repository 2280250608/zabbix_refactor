"""
مسئولیت: تعریف مدل‌های مستقل از ارائه‌دهنده برای چرخه اعلان.

وظایف:
- نگهداری درخواست ارسال اعلان خودرو
- نگهداری نتیجه ارسال و وضعیت تحویل
- اعتبارسنجی داده‌های ورودی و خروجی

وابستگی‌ها: فقط کتابخانه استاندارد Python.
محدودیت: این مدل‌ها ارسال پیام، ثبت Audit یا ارتباط با سرویس خارجی انجام نمی‌دهند.
"""

from dataclasses import dataclass
from typing import Optional


@dataclass(frozen=True)
class NotificationRequest:
    vehicle_id: str
    message: str
    problem_count: int
    notification_type: str = "vehicle_problems"
    notification_id: Optional[str] = None

    def __post_init__(self):
        if not str(self.vehicle_id).isdigit():
            raise ValueError("vehicle_id must be numeric.")

        if not isinstance(self.message, str) or not self.message.strip():
            raise ValueError("message must not be empty.")

        if (
            isinstance(self.problem_count, bool)
            or not isinstance(self.problem_count, int)
            or self.problem_count < 0
        ):
            raise ValueError("problem_count must be a non-negative integer.")

        if (
            not isinstance(self.notification_type, str)
            or not self.notification_type.strip()
        ):
            raise ValueError("notification_type must not be empty.")

        if self.notification_id is not None:
            if (
                not isinstance(self.notification_id, str)
                or not self.notification_id.strip()
            ):
                raise ValueError("notification_id must be a non-empty string.")


@dataclass(frozen=True)
class NotificationResult:
    success: bool
    sent: bool
    problem_count: int
    provider: str
    message_id: Optional[str] = None
    error_type: Optional[str] = None

    def __post_init__(self):
        if not isinstance(self.success, bool) or not isinstance(self.sent, bool):
            raise ValueError("success and sent must be boolean.")

        if self.sent and not self.success:
            raise ValueError("A failed notification cannot be marked as sent.")

        if (
            isinstance(self.problem_count, bool)
            or not isinstance(self.problem_count, int)
            or self.problem_count < 0
        ):
            raise ValueError("problem_count must be a non-negative integer.")

        if not isinstance(self.provider, str) or not self.provider.strip():
            raise ValueError("provider must not be empty.")
