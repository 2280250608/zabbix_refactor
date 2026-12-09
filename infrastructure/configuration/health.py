"""
مسئولیت: بارگذاری و اعتبارسنجی تنظیمات مستقل Health.
وظایف: خواندن YAML، اعتبارسنجی بخش‌ها و تعیین مسیر تنظیمات.
وابستگی‌ها: PyYAML و کتابخانه استاندارد.
محدودیت: تنظیمات Health از JSON عمومی Monitoring جدا نگه داشته می‌شود.
"""

import copy
import os

import yaml


PROJECT_ROOT = os.path.abspath(
    os.path.join(os.path.dirname(__file__), "..", "..")
)


def load_health_config(path=None):
    path = path or os.environ.get("FLEET_HEALTH_CONFIG") or os.path.join(
        PROJECT_ROOT, "config", "health_config.yaml"
    )

    with open(path, "r", encoding="utf-8") as stream:
        config = yaml.safe_load(stream)

    if not isinstance(config, dict):
        raise ValueError("Invalid Health configuration.")

    for section in ("health", "equipment_rules"):
        if not isinstance(config.get(section), dict):
            raise ValueError("Missing or invalid section: " + section)

    health = config["health"]

    for key, default in (
        ("evaluation_interval", 60),
        ("data_timeout", 180),
        ("problem_severity_threshold", 2),
    ):
        value = int(health.get(key, default))
        if value < 0:
            raise ValueError("Invalid Health setting: " + key)
        health[key] = value

    if health["evaluation_interval"] <= 0:
        raise ValueError("evaluation_interval must be positive.")

    if health["data_timeout"] <= 0:
        raise ValueError("data_timeout must be positive.")

    return copy.deepcopy(config)
