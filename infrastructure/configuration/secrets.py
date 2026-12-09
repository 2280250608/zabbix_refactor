"""
مسئولیت: خواندن امن اطلاعات محرمانه سامانه.
وظایف: دریافت Token از فایل تعیین‌شده در تنظیمات و کنترل خالی نبودن آن.
وابستگی‌ها: کتابخانه استاندارد Python.
محدودیت: مقدار Secret هرگز در پیام خطا یا گزارش چاپ نمی‌شود.
"""

from pathlib import Path


class SecretError(RuntimeError):
    """خطا در دریافت اطلاعات محرمانه."""


def read_secret(file_path):
    if not isinstance(file_path, str) or not file_path.strip():
        raise SecretError("Secret file path is not configured.")

    path = Path(file_path)

    try:
        value = path.read_text(encoding="utf-8").strip()
    except OSError:
        raise SecretError("Cannot read configured secret file.")

    if not value:
        raise SecretError("Configured secret file is empty.")

    return value
