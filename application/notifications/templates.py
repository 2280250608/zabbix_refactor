"""
مسئولیت: تولید متن فارسی و استاندارد اعلان مشکلات خودرو.

وظایف:
- ترجمه عنوان‌های فنی شناخته‌شده به فارسی
- تعیین برچسب فارسی شدت هشدار
- تبدیل تاریخ میلادی به شمسی
- تبدیل ارقام انگلیسی به فارسی
- محاسبه مدت سپری‌شده از شروع مشکل
- تولید متن نهایی گزارش مشکلات خودرو

وابستگی‌ها: فقط کتابخانه استاندارد Python.

محدودیت‌ها:
- این ماژول به Zabbix، شبکه، فایل و ارائه‌دهنده اعلان وابسته نیست.
- عنوان‌های ناشناخته عمداً به‌صورت عمومی ترجمه می‌شوند.
- منطقه زمانی مطابق رفتار نسخه قدیمی، ثابت و برابر تهران است.
"""

import re
from datetime import datetime, timezone, timedelta


TEHRAN_TZ = timezone(timedelta(hours=3, minutes=30))


def severity_label(value):
    labels = {
        0: "نامشخص",
        1: "اطلاعات",
        2: "هشدار",
        3: "متوسط",
        4: "بالا",
        5: "بحرانی",
    }
    try:
        return labels.get(int(value), "نامشخص")
    except (TypeError, ValueError):
        return "نامشخص"


def to_jalali(gy, gm, gd):
    g_days = [31, 28, 31, 30, 31, 30, 31, 31, 30, 31, 30, 31]

    gy -= 1600
    gm -= 1
    gd -= 1

    day_no = (
        365 * gy
        + (gy + 3) // 4
        - (gy + 99) // 100
        + (gy + 399) // 400
    )

    for i in range(gm):
        day_no += g_days[i]

    if gm > 1 and (
        (gy + 1600) % 4 == 0
        and (
            (gy + 1600) % 100 != 0
            or (gy + 1600) % 400 == 0
        )
    ):
        day_no += 1

    day_no += gd
    day_no -= 79

    cycle = day_no // 12053
    day_no %= 12053

    jy = 979 + 33 * cycle + 4 * (day_no // 1461)
    day_no %= 1461

    if day_no >= 366:
        jy += (day_no - 1) // 365
        day_no = (day_no - 1) % 365

    if day_no < 186:
        jm = 1 + day_no // 31
        jd = 1 + day_no % 31
    else:
        jm = 7 + (day_no - 186) // 30
        jd = 1 + (day_no - 186) % 30

    return jy, jm, jd


def persian_digits(value):
    return str(value).translate(
        str.maketrans("0123456789", "۰۱۲۳۴۵۶۷۸۹")
    )


def problem_start_details(clock):
    try:
        started = datetime.fromtimestamp(int(clock), TEHRAN_TZ)
        jy, jm, jd = to_jalali(
            started.year, started.month, started.day
        )

        now = datetime.now(TEHRAN_TZ)
        elapsed = max(0, int((now - started).total_seconds()))

        days, remainder = divmod(elapsed, 86400)
        hours, remainder = divmod(remainder, 3600)
        minutes = remainder // 60

        duration_parts = []
        if days:
            duration_parts.append("{} روز".format(days))
        if hours:
            duration_parts.append("{} ساعت".format(hours))
        if minutes or not duration_parts:
            duration_parts.append("{} دقیقه".format(minutes))

        duration = " و ".join(
            persian_digits(part.split()[0]) + " " + part.split()[1]
            for part in duration_parts
        )

        return (
            persian_digits("{:04d}/{:02d}/{:02d}".format(jy, jm, jd)),
            persian_digits(started.strftime("%H:%M:%S")),
            duration,
        )

    except (TypeError, ValueError, OverflowError, OSError):
        return "نامشخص", "نامشخص", "نامشخص"


def translate_problem_title(title):
    original = str(title or "").strip()
    value = re.sub(r"^#\d+\s*:\s*", "", original).strip()

    if re.search(r"High CPU utilization", value, re.I):
        return "میزان استفاده از پردازنده خودرو بیش از حد مجاز است"

    match = re.match(
        r"Camera\s+(\d+):\s*(Unreachable|Snapshot unavailable)",
        value,
        re.I,
    )
    if match:
        number, condition = match.groups()
        if condition.lower() == "unreachable":
            return "ارتباط با دوربین شماره {} قطع شده است".format(number)
        return "تصویر دوربین شماره {} دریافت نمی‌شود".format(number)

    match = re.match(
        r"Disk-\d+:\s*Disk space is (critically low|low)",
        value,
        re.I,
    )
    if match:
        if match.group(1).lower() == "critically low":
            return "فضای ذخیره‌سازی دستگاه تقریباً پر شده است"
        return "فضای خالی ذخیره‌سازی دستگاه کم است"

    fleet_translations = {
        "Fleet: Severe network instability":
            "ناپایداری شدید شبکه",
        "Fleet: Router boot belongs to previous day":
            "روتر از روز قبل روشن مانده و راه‌اندازی مجدد نشده است",
        "Fleet: Router rebooted during current day":
            "روتر در طول امروز راه‌اندازی مجدد شده است",
    }
    if original in fleet_translations:
        return fleet_translations[original]

    match = re.match(r"Interface\s+(.+?):\s*(.+)$", value, re.I)
    if match:
        interface, condition = match.groups()
        interface_key = re.sub(
            r"\([^)]*\)", "", interface
        ).strip().lower()

        interface_names = {
            "car bridge": "پل شبکه خودرو",
            "l2tp2fuelarea": "تونل ارتباطی سوخت",
            "sstp2fuelarea": "تونل ارتباطی سوخت",
            "ether1": "درگاه شبکه ۱",
            "ether2": "درگاه شبکه ۲",
            "ether3": "درگاه شبکه ۳",
            "ether4": "درگاه شبکه ۴",
            "lte1": "مودم سیم‌کارتی",
            "wifi1": "رابط وای‌فای",
        }

        interface_fa = interface_names.get(
            interface_key, "رابط شبکه"
        )
        condition_key = condition.strip().lower()

        if condition_key == "ethernet has changed to lower speed than it was before":
            return "سرعت اتصال {} نسبت به قبل کاهش یافته است".format(interface_fa)

        if condition_key == "high bandwidth usage":
            return "مصرف پهنای باند {} بیش از حد مجاز است".format(interface_fa)

        if condition_key == "high error rate":
            return "میزان خطای ارتباطی {} بالا است".format(interface_fa)

        if condition_key == "link down":
            return "ارتباط {} قطع شده است".format(interface_fa)

        lte_metrics = {
            "lte modem rsrp is low":
                "قدرت سیگنال دریافتی مودم سیم‌کارتی (RSRP) ضعیف است",
            "lte modem rsrq is low":
                "کیفیت سیگنال مودم سیم‌کارتی (RSRQ) پایین است",
            "lte modem rssi is low":
                "قدرت سیگنال مودم سیم‌کارتی (RSSI) ضعیف است",
            "lte modem sinr is low":
                "کیفیت سیگنال مودم سیم‌کارتی (SINR) پایین است",
        }

        if condition_key in lte_metrics:
            return lte_metrics[condition_key]

    mikrotik_translations = {
        "Mikrotik: Device has been replaced":
            "مشخصات دستگاه روتر تغییر کرده است",
        "Mikrotik: Firmware has changed":
            "نسخه نرم‌افزار روتر تغییر کرده است",
        "Mikrotik: High ICMP ping loss":
            "میزان از دست رفتن بسته‌های ارتباطی روتر بالا است",
        "Mikrotik: High ICMP ping response time":
            "پاسخ‌دهی روتر به درخواست‌های شبکه کند شده است",
        "Mikrotik: High memory utilization":
            "میزان استفاده از حافظه روتر بیش از حد مجاز است",
        "Mikrotik: Host has been restarted":
            "روتر راه‌اندازی مجدد شده است",
        "Mikrotik: No SNMP data collection":
            "دریافت اطلاعات وضعیت روتر متوقف شده است",
        "Mikrotik: Operating system description has changed":
            "اطلاعات سیستم‌عامل روتر تغییر کرده است",
        "Mikrotik: System name has changed":
            "نام روتر تغییر کرده است",
        "Mikrotik: Unavailable by ICMP ping":
            "ارتباط شبکه‌ای با روتر برقرار نیست",
    }

    if original in mikrotik_translations:
        return mikrotik_translations[original]
    if value in mikrotik_translations:
        return mikrotik_translations[value]

    nvr_translations = {
        "NVR: Device unreachable":
            "ارتباط با دستگاه ضبط تصاویر قطع شده است",
        "NVR: HTTP service unavailable":
            "سرویس وب دستگاه ضبط تصاویر در دسترس نیست",
        "NVR: RTSP service unavailable":
            "سرویس انتقال تصویر دستگاه ضبط در دسترس نیست",
    }

    if original in nvr_translations:
        return nvr_translations[original]
    if value in nvr_translations:
        return nvr_translations[value]

    return "هشدار فنی جدید؛ برای مشاهده جزئیات به پنل مانیتورینگ مراجعه کنید"


def vehicle_problems_message(vehicle_id, problems):
    if not str(vehicle_id).isdigit():
        raise ValueError("شناسه خودرو معتبر نیست.")

    if not isinstance(problems, list):
        raise ValueError("ساختار فهرست مشکلات معتبر نیست.")

    lines = [
        "🚨 گزارش مشکلات فعال خودرو",
        "خودرو: {}".format(vehicle_id),
        "تعداد مشکلات: {}".format(len(problems)),
        "",
    ]

    for index, problem in enumerate(problems, 1):
        if not isinstance(problem, dict):
            raise ValueError("ساختار یکی از مشکلات معتبر نیست.")

        raw_description = (
            problem.get("name")
            or problem.get("description")
            or problem.get("event_name")
            or "مشکل بدون عنوان"
        )
        description = translate_problem_title(raw_description)
        severity = severity_label(
            problem.get("severity", problem.get("priority"))
        )

        lines.append("{}. {}".format(index, description))
        lines.append("   شدت: {}".format(severity))

        start_date, start_time, elapsed = problem_start_details(
            problem.get("clock")
        )
        lines.append("   تاریخ شروع: {}".format(start_date))
        lines.append("   ساعت شروع: {}".format(start_time))
        lines.append("   مدت سپری‌شده: {}".format(elapsed))

    lines.extend(["", "سامانه مانیتورینگ ناوگان"])
    return "\n".join(lines)


def reboot_alert_message(vehicle_id, alert_type, detected_at, boot_timestamp):
    """
    مسئولیت: ساخت پیام فارسی هشدار راه‌اندازی مجدد یا روشن‌ماندن روتر.
    وابستگی‌ها: برچسب‌های دامنه هشدار و توابع تبدیل تاریخ موجود.
    محدودیت: فقط قالب‌بندی انجام می‌دهد و هیچ اعلانی ارسال نمی‌کند.
    """
    from domain.alerts.policies import ALERT_LABELS

    if not str(vehicle_id).isdigit():
        raise ValueError("شناسه خودرو معتبر نیست.")

    alert_label = ALERT_LABELS.get(alert_type)
    if not alert_label:
        raise ValueError("نوع هشدار معتبر نیست.")

    detected_date, detected_time, _ = problem_start_details(detected_at)
    boot_date, boot_time, _ = problem_start_details(boot_timestamp)

    return "\n".join([
        "🚨 هشدار وضعیت روتر خودرو",
        "خودرو: {}".format(vehicle_id),
        "نوع هشدار: {}".format(alert_label),
        "زمان تشخیص: {} {}".format(detected_date, detected_time),
        "زمان راه‌اندازی روتر: {} {}".format(boot_date, boot_time),
        "",
        "سامانه مانیتورینگ ناوگان",
    ])
