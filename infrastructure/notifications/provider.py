"""
مسئولیت: تعریف قرارداد مشترک ارائه‌دهندگان اعلان.

وظایف:
- تعیین رابط ارسال پیام برای Providerها
- یکسان‌سازی نحوه فراخوانی ارائه‌دهندگان مختلف

وابستگی‌ها: فقط کتابخانه استاندارد Python.
محدودیت:
- مدیریت تنظیمات و Secretها در این قرارداد انجام نمی‌شود.
- ثبت Audit و تصمیم‌گیری درباره زمان ارسال بر عهده لایه‌های دیگر است.
"""

from abc import ABC, abstractmethod


class NotificationProvider(ABC):
    """رابط پایه برای ارائه‌دهندگان پیام."""

    @property
    @abstractmethod
    def name(self):
        """نام ثابت ارائه‌دهنده."""
        raise NotImplementedError

    @abstractmethod
    def send_message(self, message):
        """
        ارسال یک پیام متنی.

        خروجی:
            شناسه پیام در صورت پشتیبانی Provider؛ در غیر این صورت None.

        خطا:
            پیاده‌سازی Provider باید خطاهای ارتباطی را به خطای مشخص
            همان Provider تبدیل کند.
        """
        raise NotImplementedError
