"""
مسئولیت: توابع مشترک و مستقل از Zabbix برای ارزیابی تجهیزات.
وظایف: یافتن Item، کنترل تازگی داده، تبدیل مقدار و ثبت نتیجه.
وابستگی‌ها: کتابخانه استاندارد.
محدودیت: این ماژول هیچ درخواست خارجی ارسال نمی‌کند.
"""

import time


def find_item(items, name):
    matches = [item for item in items if item.get("name") == name]
    if not matches:
        return None
    return max(matches, key=lambda item: int(item.get("lastclock") or 0))


def is_data_fresh(item, timeout, now=None):
    if item is None or str(item.get("state", "0")) != "0":
        return False
    try:
        lastclock = int(item.get("lastclock") or 0)
    except (TypeError, ValueError):
        return False
    if lastclock <= 0:
        return False
    now = time.time() if now is None else float(now)
    age = now - lastclock
    return 0 <= age <= int(timeout)


def value_is_one(item):
    try:
        return float(item["lastvalue"]) == 1.0
    except (KeyError, TypeError, ValueError):
        return False


def add_problem(problems, equipment, description, severity):
    for problem in problems:
        if (
            problem["equipment"] == equipment
            and problem["description"] == description
        ):
            return
    problems.append({
        "equipment": equipment,
        "description": description,
        "severity": int(severity),
    })


def add_unknown(unknowns, message):
    if message not in unknowns:
        unknowns.append(message)


def add_notification(notifications, equipment, description, severity=1):
    for item in notifications:
        if (
            item["equipment"] == equipment
            and item["description"] == description
        ):
            return
    notifications.append({
        "equipment": equipment,
        "description": description,
        "severity": int(severity),
    })


def equipment_problems(problems, equipment):
    return [
        {"description": item["description"], "severity": item["severity"]}
        for item in problems if item["equipment"] == equipment
    ]


def filter_triggers(triggers, config, prefix=None):
    include = config.get("health_triggers", {}).get("include", [])
    result = []
    for trigger in triggers:
        description = trigger.get("description", "")
        if include and description in include:
            result.append(trigger)
        elif not include and prefix and description.startswith(prefix):
            result.append(trigger)
    return result
