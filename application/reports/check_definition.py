# -*- coding: utf-8 -*-
"""
مسئولیت: شناسایی نوع تجهیز و عنوان بررسی از روی نام Item زبیکس.

وظایف:
- نگهداری نگاشت متمرکز نام Itemها به نوع تجهیز و عنوان فارسی بررسی
- شناسایی بررسی‌های پویای Interface مربوط به Wi-Fi
- شناسایی Ping و Snapshot سه دوربین

وابستگی‌ها:
- ندارد

محدودیت:
- فقط منطق شناسایی را اجرا می‌کند و هیچ درخواستی به زبیکس نمی‌فرستد.
"""

CHECK_NAMES = {
    "router": {
        "Mikrotik: SNMP agent availability": "دسترس‌پذیری SNMP",
        "Mikrotik: ICMP ping": "Ping روتر",
    },
    "nvr": {
        "NVR: ICMP ping": "Ping دستگاه NVR",
        "NVR: HTTP service status": "سرویس HTTP",
        "NVR: RTSP service status": "سرویس RTSP",
    },
    "camera": {},
    "overall": {
        "Vehicle: Overall Health": "سلامت کلی خودرو",
    },
}


def check_definition(item):
    """نوع تجهیز و عنوان بررسی را از روی نام Item تعیین می‌کند."""
    name = item.get("name", "")

    for equipment, checks in CHECK_NAMES.items():
        if name in checks:
            return equipment, checks[name]

    if (
        name.startswith("Interface ")
        and "Operational status" in name
        and "wifi" in name.lower()
    ):
        return "wifi", "وضعیت عملیاتی Wi-Fi"

    for number in range(1, 4):
        if name == "Camera {}: ICMP ping".format(number):
            return "camera", "دوربین {} - Ping".format(number)

        if name in (
            "Camera {}: Snapshot availability".format(number),
            "Camera {}: Snapshot availability (Worker)".format(number),
        ):
            return "camera", "دوربین {} - دریافت تصویر".format(number)

    return None
