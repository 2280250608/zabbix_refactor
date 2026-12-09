"""
مسئولیت: راه‌اندازی Logging مشترک سامانه.
وظایف:
- ایجاد Logger استاندارد برای اجزای پروژه
- ثبت زمان، سطح و نام Logger
- ارسال خروجی به stdout برای مدیریت توسط systemd
وابستگی‌ها: logging از کتابخانه استاندارد Python.
محدودیت:
- هیچ Secret یا اطلاعات احراز هویت ثبت نمی‌شود.
- مدیریت و چرخش فایل Log به systemd یا تنظیمات عملیاتی واگذار می‌شود.
"""

import logging


class SafeContextFilter(logging.Filter):
    """افزودن فیلدهای امن و اختیاری به رکوردهای لاگ."""

    FIELDS = (
        "vehicle_id",
        "provider",
        "error_type",
        "failure_kind",
        "http_status",
        "provider_error_code",
    )

    def filter(self, record):
        for field in self.FIELDS:
            if not hasattr(record, field):
                setattr(record, field, "-")
            elif getattr(record, field) is None:
                setattr(record, field, "-")
        return True


def setup_logging(level=logging.INFO):
    logger = logging.getLogger("fleet_monitoring")
    logger.setLevel(level)
    logger.propagate = False

    if not logger.handlers:
        handler = logging.StreamHandler()
        handler.addFilter(SafeContextFilter())
        handler.setFormatter(logging.Formatter(
            "%(asctime)s %(levelname)s %(name)s: %(message)s"
            " | vehicle_id=%(vehicle_id)s"
            " provider=%(provider)s"
            " error_type=%(error_type)s"
            " failure_kind=%(failure_kind)s"
            " http_status=%(http_status)s"
            " provider_error_code=%(provider_error_code)s"
        ))
        logger.addHandler(handler)

    return logger
