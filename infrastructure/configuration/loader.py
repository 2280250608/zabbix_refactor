"""
مسئولیت: بارگذاری متمرکز تنظیمات پروژه.
وظایف: تعیین مسیر تنظیمات، اعتبارسنجی، Cache بر اساس زمان تغییر فایل
و فراهم‌کردن امکان بارگذاری مجدد تنظیمات.
وابستگی‌ها: configuration.schema و کتابخانه استاندارد Python.
محدودیت: هیچ Secret یا مقدار تنظیماتی را در خروجی چاپ نمی‌کند.
"""

import copy
import json
import os
import threading
from pathlib import Path

from infrastructure.configuration.schema import validate_config


PROJECT_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_CONFIG_FILE = PROJECT_ROOT / "config" / "monitoring_config.json"

_cache = {}
_cache_lock = threading.RLock()


def get_config_path(config_path=None):
    if config_path is not None:
        return Path(config_path).expanduser().resolve()

    env_path = os.environ.get("FLEET_MONITORING_CONFIG")
    if env_path:
        return Path(env_path).expanduser().resolve()

    return DEFAULT_CONFIG_FILE


def load_config(config_path=None, force_reload=False):
    path = get_config_path(config_path)

    try:
        stat = path.stat()
    except OSError:
        raise RuntimeError("Monitoring configuration file is unavailable.")

    cache_key = str(path)
    fingerprint = (stat.st_mtime_ns, stat.st_size)

    with _cache_lock:
        cached = _cache.get(cache_key)

        if (
            not force_reload
            and cached is not None
            and cached["fingerprint"] == fingerprint
        ):
            return copy.deepcopy(cached["config"])

        try:
            with path.open("r", encoding="utf-8") as file:
                config = json.load(file)
        except (OSError, ValueError):
            raise RuntimeError("Cannot load monitoring configuration.")

        validate_config(config)

        _cache[cache_key] = {
            "fingerprint": fingerprint,
            "config": config,
        }

        return copy.deepcopy(config)


def clear_config_cache():
    with _cache_lock:
        _cache.clear()
