# -*- coding: utf-8 -*-
"""
مسئولیت: محاسبه اطلاعات Uptime روتر از نمونه‌های Item دریافتی.
وظایف:
- انتخاب جدیدترین نمونه معتبر از دو کلید استاندارد Uptime
- رعایت اولویت کلیدها در صورت برابر بودن زمان نمونه
- محاسبه سن نمونه، Uptime فعلی و زمان تقریبی آخرین Boot

وابستگی‌ها: کتابخانه استاندارد Python.
محدودیت‌ها:
- فقط محاسبات انجام می‌دهد و به Zabbix یا Persistence دسترسی ندارد.
- اعتبار نمونه بر اساس max_age_seconds تعیین می‌شود.
- منطق انتخاب و محاسبه مطابق پیاده‌سازی تأییدشده قدیمی حفظ شده است.
"""

import math
import time


UPTIME_KEYS = {
    "system.hw.uptime[hrSystemUptime.0]": 0,
    "system.net.uptime[sysUpTime.0]": 1,
}


def get_router_uptime_info(items, now=None, max_age_seconds=180):
    """اطلاعات Uptime و زمان تقریبی Boot را از Itemهای Zabbix محاسبه می‌کند."""

    now = int(time.time()) if now is None else int(now)
    candidates = []

    for item in items:
        key = item.get("key_", "")
        if key not in UPTIME_KEYS:
            continue

        try:
            clock = int(item.get("lastclock") or 0)
            raw_value = float(item.get("lastvalue"))

            if clock <= 0 or not math.isfinite(raw_value) or raw_value < 0:
                continue

            sample_uptime = int(raw_value)
            priority = UPTIME_KEYS[key]

            candidates.append(
                (clock, -priority, sample_uptime, item.get("itemid"))
            )
        except (TypeError, ValueError, OverflowError):
            continue

    if not candidates:
        return {
            "uptime_seconds": None,
            "last_boot_timestamp": None,
            "last_update": None,
            "age_seconds": None,
            "fresh": False,
            "itemid": None,
        }

    clock, _, sample_uptime, itemid = max(
        candidates,
        key=lambda candidate: (candidate[0], candidate[1]),
    )

    age = max(0, now - clock)
    fresh = age <= max_age_seconds

    return {
        "uptime_seconds": sample_uptime + age if fresh else None,
        "last_boot_timestamp": (
            clock - sample_uptime
            if fresh and 0 <= sample_uptime < clock
            else None
        ),
        "last_update": clock,
        "age_seconds": age,
        "fresh": fresh,
        "itemid": itemid,
    }
