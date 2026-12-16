# -*- coding: utf-8 -*-
"""
مسئولیت: تعریف و اعتبارسنجی ساختار متمرکز تنظیمات سامانه.

وظایف:
- اعتبارسنجی تنظیمات اتصال Zabbix
- اعتبارسنجی تنظیمات اختیاری اعلان Bale
- کنترل نوع و اعتبار مقادیر تنظیمات

وابستگی‌ها:
- کتابخانه استاندارد urllib.parse

محدودیت‌ها:
- مقادیر محرمانه را چاپ یا ثبت نمی‌کند.
- فعال‌بودن تنظیمات Bale به‌معنای مجازبودن ارسال خودکار نیست.
"""

from urllib.parse import urlparse


class ConfigurationError(ValueError):
    """خطای ساختار یا مقدار تنظیمات."""


REPORT_CACHE_DEFAULTS = {
    "enabled": True,
    "max_rows": 60000,
    "overlap_rows": 10000,
    "shift_rows": 50000,
    "live_refresh_seconds": 60,
    "max_reports": 8,
}


def get_report_cache_config(config):
    """تنظیمات کامل و معتبر Cache گزارش‌ها."""
    if not isinstance(config, dict):
        raise ConfigurationError("Configuration root must be an object.")

    if "report_cache" not in config:
        section = {}
    else:
        section = config["report_cache"]
        if not isinstance(section, dict):
            raise ConfigurationError("Invalid 'report_cache' section.")

    result = dict(REPORT_CACHE_DEFAULTS)
    result.update(section)

    if not isinstance(result["enabled"], bool):
        raise ConfigurationError("report_cache.enabled must be boolean.")

    for key in (
        "max_rows", "overlap_rows", "shift_rows",
        "live_refresh_seconds", "max_reports",
    ):
        value = result[key]
        if isinstance(value, bool) or not isinstance(value, int) or value <= 0:
            raise ConfigurationError(
                "report_cache.%s must be a positive integer." % key
            )

    if result["max_rows"] != result["overlap_rows"] + result["shift_rows"]:
        raise ConfigurationError(
            "report_cache.max_rows must equal overlap_rows + shift_rows."
        )

    if result["overlap_rows"] >= result["max_rows"]:
        raise ConfigurationError(
            "report_cache.overlap_rows must be less than max_rows."
        )

    return result


def validate_config(config):
    if not isinstance(config, dict):
        raise ConfigurationError("Configuration root must be an object.")

    zabbix = config.get("zabbix")
    if not isinstance(zabbix, dict):
        raise ConfigurationError("Missing or invalid 'zabbix' section.")

    for key in ("api_url", "token_file"):
        value = zabbix.get(key)
        if not isinstance(value, str) or not value.strip():
            raise ConfigurationError(
                "Missing or invalid configuration key: zabbix.%s" % key
            )

    parsed = urlparse(zabbix["api_url"])
    if parsed.scheme not in ("http", "https") or not parsed.netloc:
        raise ConfigurationError("Invalid zabbix.api_url.")

    if "host_group" in zabbix:
        value = zabbix["host_group"]
        if not isinstance(value, str) or not value.strip():
            raise ConfigurationError("Invalid zabbix.host_group.")

    monitoring = config.get("monitoring")
    if monitoring is not None:
        if not isinstance(monitoring, dict):
            raise ConfigurationError("Invalid 'monitoring' section.")

        packets = monitoring.get("icmp_packets")
        if (
            isinstance(packets, bool)
            or not isinstance(packets, int)
            or packets != 10
        ):
            raise ConfigurationError(
                "monitoring.icmp_packets must be exactly 10."
            )

        if monitoring.get("icmp_interval") != "1m":
            raise ConfigurationError(
                "monitoring.icmp_interval must remain 1m."
            )

    camera = config.get("camera")
    if camera is not None:
        if not isinstance(camera, dict):
            raise ConfigurationError("Invalid 'camera' section.")

        for key in ("snapshot_interval", "history"):
            value = camera.get(key)
            if not isinstance(value, str) or not value.strip():
                raise ConfigurationError(
                    "Missing or invalid configuration key: camera.%s" % key
                )

        protocol = camera.get("protocol")
        if protocol not in ("http", "https"):
            raise ConfigurationError("camera.protocol must be http or https.")

        snapshot_path = camera.get("snapshot_path")
        if (
            not isinstance(snapshot_path, str)
            or not snapshot_path.startswith("/")
            or snapshot_path.startswith("//")
        ):
            raise ConfigurationError("Invalid camera.snapshot_path.")

        credentials_file = camera.get("credentials_file")
        if (
            not isinstance(credentials_file, str)
            or not credentials_file.strip()
            or credentials_file.startswith("/")
        ):
            raise ConfigurationError(
                "camera.credentials_file must be a relative path."
            )

        timeout = camera.get("request_timeout", 15)
        if (
            isinstance(timeout, bool)
            or not isinstance(timeout, (int, float))
            or timeout <= 0
        ):
            raise ConfigurationError(
                "camera.request_timeout must be positive."
            )

        workers = camera.get("max_workers", 12)
        if (
            isinstance(workers, bool)
            or not isinstance(workers, int)
            or workers < 1
            or workers > 64
        ):
            raise ConfigurationError(
                "camera.max_workers must be between 1 and 64."
            )

    notifications = config.get("notifications")
    if notifications is not None:
        if not isinstance(notifications, dict):
            raise ConfigurationError("Invalid 'notifications' section.")

        bale = notifications.get("bale")
        if bale is not None:
            if not isinstance(bale, dict):
                raise ConfigurationError("Invalid 'notifications.bale' section.")

            enabled = bale.get("enabled", False)
            if not isinstance(enabled, bool):
                raise ConfigurationError(
                    "notifications.bale.enabled must be boolean."
                )

            for key in ("token", "chat_id"):
                value = bale.get(key, "")
                if not isinstance(value, (str, int)) or isinstance(value, bool):
                    raise ConfigurationError(
                        "Invalid notifications.bale.%s." % key
                    )

            timeout = bale.get("timeout", 15)
            if (
                isinstance(timeout, bool)
                or not isinstance(timeout, (int, float))
                or timeout <= 0
            ):
                raise ConfigurationError(
                    "notifications.bale.timeout must be positive."
                )

            if enabled and (
                not str(bale.get("token", "")).strip()
                or not str(bale.get("chat_id", "")).strip()
            ):
                raise ConfigurationError(
                    "Enabled Bale configuration requires token and chat_id."
                )

    get_report_cache_config(config)

    return config
