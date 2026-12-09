# -*- coding: utf-8 -*-
"""
مسئولیت: تصمیم‌گیری خالص درباره هشدارهای Reboot و Overnight روتر.
وظایف:
- تشخیص تغییر زمان Boot بین دو نمونه متوالی معتبر
- تشخیص تعلق Boot به روز قبل بر اساس ساعت تهران
- جلوگیری از تکرار هشدار برای یک زمان Boot
- حفظ تمام فیلدهای رکورد وضعیت قبلی

وابستگی‌ها: کتابخانه استاندارد Python و سیاست‌های هشدار Domain.
محدودیت‌ها:
- هیچ ارتباطی با Zabbix، فایل، شبکه یا ارسال پیام ندارد.
- فقط نمونه تازه را برای تشخیص بررسی می‌کند.
- وضعیت Problem فعال و وجود Trigger از بیرون به آن داده می‌شود.
"""

from datetime import datetime, timedelta, timezone

from domain.alerts.policies import ALERT_TYPES


TEHRAN_TZ = timezone(timedelta(hours=3, minutes=30))
REBOOT_TOLERANCE_SECONDS = 5

STATE_FIELDS = (
    "last_sample_clock",
    "last_sample_uptime",
    "last_sample_itemid",
    "last_boot_timestamp",
    "last_reboot_alert_boot",
    "last_overnight_alert_boot",
)


def evaluate_reboot_alerts(
    uptime,
    previous_record=None,
    reboot_trigger_exists=False,
    overnight_trigger_exists=False,
    reboot_problem_active=False,
    overnight_problem_active=False,
):
    """
    وضعیت قبلی و نمونه Uptime را ارزیابی می‌کند.

    خروجی:
      {
        "record": رکورد جدید،
        "alerts": فهرست نوع هشدارهای قابل ایجاد،
        "changed": آیا نمونه جدید ثبت شده است
      }
    """
    if not isinstance(uptime, dict):
        raise TypeError("uptime must be a dictionary")

    if previous_record is None:
        previous_record = {}

    if not isinstance(previous_record, dict):
        raise TypeError("previous_record must be a dictionary")

    record = dict(previous_record)

    for key in STATE_FIELDS:
        record.setdefault(key, None)

    alerts = []
    changed = False

    if uptime.get("fresh") is not True:
        return {
            "record": record,
            "alerts": alerts,
            "changed": changed,
        }

    try:
        sample_clock = int(uptime.get("last_update"))
        age_seconds = int(uptime.get("age_seconds") or 0)
        sample_uptime = int(uptime.get("uptime_seconds")) - age_seconds
        itemid = str(uptime.get("itemid") or "")

        if sample_clock <= 0 or sample_uptime < 0 or not itemid:
            raise ValueError("Invalid uptime sample")

    except (TypeError, ValueError, OverflowError):
        return {
            "record": record,
            "alerts": alerts,
            "changed": changed,
        }

    previous_clock = record.get("last_sample_clock")
    previous_uptime = record.get("last_sample_uptime")
    previous_itemid = str(record.get("last_sample_itemid") or "")

    current_boot = sample_clock - sample_uptime

    current_day = datetime.fromtimestamp(
        sample_clock, TEHRAN_TZ
    ).date()

    boot_day = (
        datetime.fromtimestamp(current_boot, TEHRAN_TZ).date()
        if current_boot
        else None
    )

    previous_boot = None
    previous_day = None

    if previous_clock is not None and previous_uptime is not None:
        previous_boot = int(previous_clock) - int(previous_uptime)
        previous_day = datetime.fromtimestamp(
            int(previous_clock), TEHRAN_TZ
        ).date()

    is_new_sample = (
        previous_clock is None
        or sample_clock > int(previous_clock)
    )

    if is_new_sample:
        if (
            previous_boot is not None
            and previous_itemid == itemid
            and previous_day == current_day
            and abs(current_boot - previous_boot) > REBOOT_TOLERANCE_SECONDS
            and boot_day == current_day
            and str(record.get("last_reboot_alert_boot") or "") != str(current_boot)
            and reboot_trigger_exists
            and not reboot_problem_active
        ):
            alerts.append("reboot")
            record["last_reboot_alert_boot"] = current_boot

        if (
            boot_day is not None
            and current_day - boot_day == timedelta(days=1)
            and str(record.get("last_overnight_alert_boot") or "") != str(current_boot)
            and overnight_trigger_exists
            and not overnight_problem_active
        ):
            alerts.append("overnight")
            record["last_overnight_alert_boot"] = current_boot

        record["last_sample_clock"] = sample_clock
        record["last_sample_uptime"] = sample_uptime
        record["last_sample_itemid"] = itemid
        record["last_boot_timestamp"] = current_boot
        changed = True

    return {
        "record": record,
        "alerts": alerts,
        "changed": changed,
    }
