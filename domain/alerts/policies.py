"""
مسئولیت: تعریف سیاست‌ها و مقادیر معتبر هشدارهای ناوگان.
وظایف:
- تعیین انواع هشدارهای پشتیبانی‌شده
- نگاشت نوع هشدار به کلید Trapper و عنوان فارسی
- اعتبارسنجی نوع هشدار
وابستگی‌ها: فقط کتابخانه استاندارد Python.
محدودیت: این فایل عملیات ارسال یا تغییر وضعیت در Zabbix انجام نمی‌دهد.
"""

ALERT_KEYS = {
    "reboot": "fleet.router.reboot_alert",
    "overnight": "fleet.router.overnight_alert",
}

ALERT_LABELS = {
    "reboot": "هشدار ON/OFF",
    "overnight": "روشن‌ماندن از روز قبل",
}

ALERT_TYPES = tuple(ALERT_KEYS.keys())


def normalize_alert_type(value):
    """نوع هشدار را اعتبارسنجی و به رشته استاندارد تبدیل می‌کند."""
    alert_type = str(value or "").strip().lower()

    if alert_type not in ALERT_KEYS:
        raise ValueError("نوع هشدار پشتیبانی نمی‌شود.")

    return alert_type


def get_alert_key(alert_type):
    """کلید Trapper متناظر با نوع هشدار را برمی‌گرداند."""
    return ALERT_KEYS[normalize_alert_type(alert_type)]


def get_alert_label(alert_type):
    """عنوان فارسی نوع هشدار را برمی‌گرداند."""
    return ALERT_LABELS[normalize_alert_type(alert_type)]
