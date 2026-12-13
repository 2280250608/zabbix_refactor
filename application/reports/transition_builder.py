"""
مسئولیت: پردازش تغییر وضعیت تجهیزات در گزارش‌ها.
وظایف: اعمال وابستگی روتر و آماده‌سازی داده‌های تغییر وضعیت.
وابستگی‌ها: ماژول مستقل interval_builder.
"""

from datetime import datetime

from application.reports.interval_builder import format_time, duration_text


def apply_router_dependency(selected_items, intervals_by_item):
    """
    وضعیت تجهیزات وابسته را در زمان ناپایداری یا قطعی روتر نامشخص می‌کند.
    علت وابستگی حفظ می‌شود تا ناپایداری با قطعی اشتباه نشود.
    """
    outages_by_vehicle = {}

    for item in selected_items:
        if (
            item.get("_equipment") != "router"
            or item.get("_check_label") != "Ping روتر"
        ):
            continue

        vehicle_id = str(item.get("_vehicle_id", ""))
        for interval in intervals_by_item.get(str(item["itemid"]), []):
            status = interval.get("status")
            if status in ("problem", "unstable", "disconnected"):
                outages_by_vehicle.setdefault(vehicle_id, []).append(
                    (int(interval["start"]), int(interval["end"]), status)
                )

    for vehicle_id, outages in outages_by_vehicle.items():
        # ادغام بازه‌های هم‌پوشان یا متوالی روتر
        outages.sort(key=lambda value: (value[0], value[1]))
        merged = []

        for start, end, status in outages:
            normalized = "disconnected" if status == "problem" else status

            if merged and start <= merged[-1][1]:
                previous_start, previous_end, previous_status = merged[-1]
                priority = {
                    "problem": 0,
                    "unstable": 1,
                    "disconnected": 2,
                }
                selected_status = max(
                    (previous_status, normalized),
                    key=lambda value: priority[value],
                )
                merged[-1] = (
                    previous_start,
                    max(previous_end, end),
                    selected_status,
                )
            else:
                merged.append((start, end, normalized))

        outages = merged

        for item in selected_items:
            if str(item.get("_vehicle_id", "")) != vehicle_id:
                continue
            if item.get("_equipment") not in ("nvr", "camera", "wifi"):
                continue

            item_id = str(item["itemid"])
            adjusted = []

            for interval in intervals_by_item.get(item_id, []):
                start = int(interval["start"])
                end = int(interval["end"])
                boundaries = {start, end}

                for outage_start, outage_end, _ in outages:
                    if outage_start < end and outage_end > start:
                        boundaries.add(max(start, outage_start))
                        boundaries.add(min(end, outage_end))

                points = sorted(boundaries)
                for left, right in zip(points, points[1:]):
                    if right <= left:
                        continue

                    active = [
                        status for outage_start, outage_end, status in outages
                        if outage_start < right and outage_end > left
                    ]

                    part = dict(interval)
                    part.update({
                        "start": left,
                        "end": right,
                        "start_text": format_time(left),
                        "end_text": format_time(right),
                        "duration_seconds": right - left,
                        "duration_text": duration_text(right - left),
                    })

                    if active:
                        cause = (
                            "disconnected"
                            if "disconnected" in active
                            else "unstable"
                        )
                        part.update({
                            "status": "unknown",
                            "status_label": "نامشخص",
                            "estimated": True,
                            "start_estimated": True,
                            "router_dependency": True,
                            "router_dependency_status": cause,
                            "router_dependency_reason": (
                                "router_disconnected"
                                if cause == "disconnected"
                                else "router_unstable"
                            ),
                            "failure_state": "",
                            "failure_state_label": "-",
                        })

                    adjusted.append(part)

            initial_failure_times = [
                int(part["initial_failure_time"])
                for part in intervals_by_item.get(item_id, [])
                if (
                    part.get("initial_failure")
                    and part.get("initial_failure_time") is not None
                )
            ]

            if any(
                outage_start <= failure_time < outage_end
                for failure_time in initial_failure_times
                for outage_start, outage_end, _ in outages
            ):
                for part in adjusted:
                    part.pop("initial_failure", None)
                    part.pop("initial_failure_time", None)

            intervals_by_item[item_id] = adjusted


def transition_status_label(status):
    """تبدیل وضعیت به عنوان فارسی گزارش."""
    return {
        "healthy": "سالم",
        "problem": "دارای مشکل",
        "unknown": "نامشخص",
        "unstable": "ناپایدار",
        "disconnected": "قطع ارتباط",
        "monitoring_error": "خطای پایش",
    }.get(status, "نامشخص")


def transition_equipment_label(interval):
    """تبدیل نوع تجهیز و شناسه بررسی به عنوان نمایشی."""
    equipment = interval.get("equipment", "")
    check = interval.get("check", "")

    if equipment == "overall":
        return "خودرو"

    if equipment == "camera" and check.startswith("دوربین "):
        return check.split(" - ")[0]

    return {
        "router": "روتر",
        "nvr": "NVR",
        "camera": "دوربین",
        "wifi": "Wi-Fi",
    }.get(equipment, equipment or "تجهیز")


def equipment_filter_matches(item, equipment_filter):
    """پشتیبانی از فیلتر نوع تجهیز و شماره دقیق دوربین."""
    if not equipment_filter:
        return True

    equipment = item.get("_equipment", "")

    if equipment_filter in ("overall", "router", "nvr", "camera", "wifi"):
        return equipment == equipment_filter

    if equipment_filter.startswith("camera:"):
        number = equipment_filter.split(":", 1)[1]
        return item.get("_check_label", "").startswith(
            "دوربین {} -".format(number)
        )

    return False


def equipment_issue_text(interval):
    """تبدیل نتیجه بررسی تجهیزات به شرح قابل فهم برای گزارش."""
    equipment = interval.get("equipment_label", "تجهیز")
    check = interval.get("check", "")
    status = interval.get("status")

    if status == "healthy":
        return "{} به‌درستی کار می‌کرده است.".format(check or equipment)

    if status == "unknown":
        return (
            "وضعیت {} مشخص نیست؛ داده کافی برای بررسی دریافت نشده است."
            .format(check or equipment)
        )

    if status == "monitoring_error":
        return (
            "داده معتبر برای پایش {} دریافت نشده است؛ "
            "این وضعیت به معنی قطعی شبکه نیست."
        ).format(check or equipment)

    if status == "unstable":
        return "ارتباط شبکه روتر ناپایدار بوده است."

    if status == "disconnected":
        return "ارتباط شبکه روتر قطع بوده است."

    descriptions = {
        "Ping روتر": "روتر به درخواست‌های شبکه پاسخ نداده است.",
        "دسترس‌پذیری SNMP": "دسترسی مدیریتی SNMP روتر برقرار نبوده است.",
        "Ping دستگاه NVR": "دستگاه NVR به درخواست Ping پاسخ نداده است.",
        "سرویس HTTP": "سرویس وب دستگاه NVR در دسترس نبوده است.",
        "سرویس RTSP": "سرویس انتقال تصویر NVR در دسترس نبوده است.",
    }

    if check in descriptions:
        return descriptions[check]

    if check.startswith("دوربین ") and "Ping" in check:
        return "{} به درخواست Ping پاسخ نداده است.".format(
            check.split(" - ")[0]
        )

    if check.startswith("دوربین ") and "دریافت تصویر" in check:
        return "دریافت تصویر از {} موفق نبوده است.".format(
            check.split(" - ")[0]
        )

    if "Wi-Fi" in check:
        return "وضعیت عملیاتی رابط Wi-Fi مشکل داشته است."

    return "در بررسی {} نتیجه ناموفق ثبت شده است.".format(
        check or equipment
    )



def build_transition_rows(
    fleet_hosts, selected_items, intervals_by_item,
    equipment_filter, start, end
):
    """ثبت تغییرات واقعی سالم و مشکل‌دار هر آیتم به‌صورت مستقل."""
    events = {}

    def make_row(item, item_id, equipment, changed_at,
                 previous_status, new_status, duration,
                 duration_kind, estimated, problem_detail):
        equipment_label = transition_equipment_label(problem_detail)
        check_label = item.get("_check_label", "")
        changed_at = int(changed_at)
        duration = max(0, int(duration))

        return {
            "vehicle_id": item["_vehicle_id"],
            "vehicle_name": item.get("_vehicle_name", ""),
            "item_id": item_id,
            "equipment": equipment,
            "equipment_label": equipment_label,
            "item_label": check_label or equipment_label,
            "change_time": changed_at,
            "change_date_text": datetime.fromtimestamp(
                changed_at
            ).strftime("%Y-%m-%d"),
            "change_clock_text": datetime.fromtimestamp(
                changed_at
            ).strftime("%H:%M:%S"),
            "change_time_text": format_time(changed_at),
            "previous_status": previous_status,
            "previous_status_label": transition_status_label(
                previous_status
            ),
            "new_status": new_status,
            "new_status_label": transition_status_label(new_status),
            "duration_seconds": duration,
            "duration_text": duration_text(duration),
            "duration_kind": duration_kind,
            "duration_estimated": bool(estimated),
            "description": equipment_issue_text(problem_detail),
        }

    for item in selected_items:
        item_id = str(item["itemid"])
        equipment = item["_equipment"]

        if not equipment_filter_matches(item, equipment_filter):
            continue

        intervals = intervals_by_item.get(item_id, [])

        # اولین وضعیت خرابی بدون ساختن وضعیت سالم مصنوعی.
        if intervals and intervals[0]["status"] == "problem":
            first = intervals[0]
            changed_at = int(first["start"])

            if start <= changed_at <= end:
                equipment_label = transition_equipment_label(first)
                problem_detail = dict(first)
                problem_detail.update({
                    "status": "problem",
                    "check": item.get("_check_label", ""),
                    "equipment_label": equipment_label,
                })

                duration = max(0, int(first["end"]) - changed_at)
                row = make_row(
                    item, item_id, equipment, changed_at,
                    "unknown", "problem", duration,
                    "مدت خرابی", False, problem_detail,
                )
                events[(item_id, changed_at, "unknown", "problem")] = row

        # رویداد خرابی اولیه؛ حتی اگر بازه جاری بعداً پوشانده شده باشد.
        initial = next(
            (part for part in intervals if part.get("initial_failure")),
            None,
        )

        if initial:
            changed_at = int(initial["initial_failure_time"])
            problem_detail = dict(initial)
            problem_detail.update({
                "status": "problem",
                "check": item.get("_check_label", ""),
                "equipment_label": transition_equipment_label(initial),
            })

            unknown_duration = max(0, changed_at - int(start))
            row = make_row(
                item, item_id, equipment, changed_at,
                "unknown", "problem", unknown_duration,
                "مدت نامشخص", False, problem_detail,
            )
            events[(item_id, changed_at, "healthy", "problem")] = row

        # وضعیت‌های نامشخص در شناسایی تغییر وضعیت قطعی نادیده گرفته می‌شوند.
        confirmed = [
            (index, part)
            for index, part in enumerate(intervals)
            if part.get("status") in ("healthy", "problem")
        ]

        # خرابی پس از یک بازه نامشخص، بدون رویداد تکراری initial.
        if (
            not initial
            and confirmed
            and confirmed[0][1]["status"] == "problem"
            and confirmed[0][0] > 0
        ):
            first = confirmed[0][1]
            changed_at = int(first["start"])

            if start <= changed_at <= end:
                previous_unknown = next(
                    (
                        part for part in reversed(
                            intervals[:confirmed[0][0]]
                        )
                        if (
                            part.get("status") == "unknown"
                            and int(part["end"]) == changed_at
                        )
                    ),
                    None,
                )

                unknown_start = (
                    int(previous_unknown["start"])
                    if previous_unknown else int(start)
                )
                unknown_duration = max(0, changed_at - unknown_start)

                problem_detail = dict(first)
                problem_detail.update({
                    "status": "problem",
                    "check": item.get("_check_label", ""),
                    "equipment_label": transition_equipment_label(first),
                })

                row = make_row(
                    item, item_id, equipment, changed_at,
                    "unknown", "problem", unknown_duration,
                    "مدت نامشخص",
                    bool(
                        previous_unknown
                        and previous_unknown.get("estimated")
                    ),
                    problem_detail,
                )
                events[(item_id, changed_at, "unknown", "problem")] = row

        # مقایسه وضعیت‌های قطعی متوالی؛ unknown میان آن‌ها نادیده گرفته می‌شود.
        for position in range(1, len(confirmed)):
            previous = confirmed[position - 1][1]
            current = confirmed[position][1]

            old_status = previous["status"]
            new_status = current["status"]

            if old_status == new_status:
                continue

            estimated_problem_start = (
                new_status == "problem"
                and bool(current.get("estimated"))
            )

            changed_at = int(current["start"])
            if changed_at < start or changed_at > end:
                continue

            # مدت فقط از بازه قطعی قبلی محاسبه می‌شود.
            if old_status == "problem" and new_status == "healthy":
                # unknown رخداد را نمی‌بندد؛ مدت تا بازیابی معتبر ادامه دارد.
                duration = max(0, changed_at - int(previous["start"]))
            else:
                duration = max(
                    0,
                    int(previous["end"]) - int(previous["start"]),
                )

            problem_detail = dict(
                current if new_status == "problem" else previous
            )
            problem_detail.update({
                "status": "problem",
                "check": item.get("_check_label", ""),
                "equipment_label": transition_equipment_label(current),
            })

            if estimated_problem_start:
                duration_kind = "(شروع تخمینی)"
                row_duration_text = "نامشخص"
            elif old_status == "healthy":
                duration_kind = "مدت سلامت"
                row_duration_text = duration_text(duration)
            else:
                duration_kind = "مدت خرابی"
                row_duration_text = duration_text(duration)

            row = make_row(
                item, item_id, equipment, changed_at,
                old_status, new_status, duration,
                duration_kind,
                (
                    False if estimated_problem_start
                    else bool(previous.get("estimated"))
                ),
                problem_detail,
            )
            row["duration_text"] = row_duration_text

            key = (item_id, changed_at, old_status, new_status)
            events[key] = row

    rows = list(events.values())
    rows.sort(key=lambda row: (
        row["change_time"], row["vehicle_id"], row["item_label"]
    ))
    return rows



def build_item_totals(
    selected_items, intervals_by_item, equipment_filter,
    report_start, report_end
):
    """محاسبه مجموع مدت سلامت، خرابی و نامشخص در محدوده گزارش."""
    totals = []

    for item in selected_items:
        equipment = item["_equipment"]
        if not equipment_filter_matches(item, equipment_filter):
            continue

        healthy_seconds = 0
        problem_seconds = 0
        unknown_seconds = 0
        item_id = str(item["itemid"])

        intervals = intervals_by_item.get(item_id, [])

        for interval in intervals:
            clipped_start = max(
                int(interval["start"]), int(report_start)
            )
            clipped_end = min(
                int(interval["end"]), int(report_end)
            )
            duration = max(0, clipped_end - clipped_start)

            if duration == 0:
                continue

            if interval["status"] == "healthy":
                healthy_seconds += duration
            elif interval["status"] == "problem":
                problem_seconds += duration
            else:
                unknown_seconds += duration

        current = intervals[-1] if intervals else {}
        current_status = current.get("status", "unknown")
        current_duration = (
            max(0, int(current["end"]) - int(current["start"]))
            if current else 0
        )

        equipment_label = transition_equipment_label({
            "equipment": equipment,
            "check": item.get("_check_label", ""),
        })

        totals.append({
            "vehicle_id": item["_vehicle_id"],
            "vehicle_name": item.get("_vehicle_name", ""),
            "item_id": item_id,
            "equipment": equipment,
            "equipment_label": equipment_label,
            "item_label": item.get("_check_label", equipment),
            "current_status": current_status,
            "current_status_label": transition_status_label(
                current_status
            ),
            "current_duration_seconds": current_duration,
            "current_duration_text": duration_text(current_duration),
            "healthy_seconds": healthy_seconds,
            "healthy_text": duration_text(healthy_seconds),
            "problem_seconds": problem_seconds,
            "problem_text": duration_text(problem_seconds),
            "unknown_seconds": unknown_seconds,
            "unknown_text": duration_text(unknown_seconds),
        })

    totals.sort(key=lambda row: (
        row["vehicle_id"], row["item_label"], row["item_id"]
    ))
    return totals
