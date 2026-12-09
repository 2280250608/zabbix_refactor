"""
مسئولیت: تعریف موجودیت‌های مستقل دامنه هشدار.
وظایف:
- نمایش رویداد، مشکل فعال و تأیید هشدار
- نگهداری شناسه‌ها و زمان‌های مرتبط با هشدار
وابستگی‌ها: فقط کتابخانه استاندارد Python.
محدودیت: این موجودیت‌ها هیچ ارتباطی با Zabbix، فایل یا سرویس خارجی ندارند.
"""

from dataclasses import dataclass
from typing import Optional


@dataclass(frozen=True)
class AlertEvent:
    """نمایش یک رویداد هشدار ثبت‌شده."""

    event_id: str
    trigger_id: str
    host_id: str
    clock: int
    name: str
    severity: int
    acknowledged: bool = False

    def __post_init__(self):
        for field_name in ("event_id", "trigger_id", "host_id"):
            value = getattr(self, field_name)
            if not str(value).strip():
                raise ValueError("%s must not be empty." % field_name)

        if int(self.clock) < 0:
            raise ValueError("Event clock must not be negative.")

        if int(self.severity) < 0:
            raise ValueError("Event severity must not be negative.")


@dataclass(frozen=True)
class AlertProblem:
    """نمایش یک Problem فعال مرتبط با خودرو."""

    event_id: str
    trigger_id: str
    host_id: str
    clock: int
    name: str
    severity: int

    def __post_init__(self):
        for field_name in ("event_id", "trigger_id", "host_id"):
            if not str(getattr(self, field_name)).strip():
                raise ValueError("%s must not be empty." % field_name)

        if int(self.clock) < 0:
            raise ValueError("Problem clock must not be negative.")

        if int(self.severity) < 0:
            raise ValueError("Problem severity must not be negative.")


@dataclass(frozen=True)
class AlertAcknowledgement:
    """اطلاعات تأیید یک هشدار توسط کاربر."""

    event_id: str
    user_id: str
    username: str
    acknowledged_at: int
    full_name: Optional[str] = None

    def __post_init__(self):
        if not str(self.event_id).strip():
            raise ValueError("Event ID must not be empty.")

        if not str(self.user_id).strip().isdigit():
            raise ValueError("User ID must be numeric.")

        if not str(self.username).strip():
            raise ValueError("Username must not be empty.")

        if int(self.acknowledged_at) <= 0:
            raise ValueError("Acknowledgement timestamp must be positive.")
