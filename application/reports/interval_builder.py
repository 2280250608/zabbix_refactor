"""
مسئولیت: ساخت بازه‌های زمانی وضعیت تجهیزات.
وظایف: تبدیل نمونه‌های تاریخچه به بازه‌های سالم، مشکل‌دار و نامشخص.
وابستگی‌ها: فقط کتابخانه استاندارد پایتون.
محدودیت: این ماژول مستقل از Zabbix و لایه‌های زیرساخت است.
"""

from datetime import datetime


REPORT_TIMEOUT = 180


def format_time(value):
    """تبدیل timestamp به زمان محلی سیستم."""
    if value is None:
        return ""
    return datetime.fromtimestamp(int(value)).strftime("%Y-%m-%d %H:%M:%S")


def item_status(value, equipment):
    """تبدیل مقدار نمونه به وضعیت استاندارد."""
    try:
        number = float(value)
    except (TypeError, ValueError):
        return "unknown"

    if equipment == "overall":
        return {
            0.0: "healthy",
            1.0: "problem",
            2.0: "unknown",
        }.get(number, "unknown")

    return "healthy" if number == 1 else "problem"


def resolve_item_status(value, equipment, status_resolver=None):
    """تبدیل مقدار History به وضعیت؛ امکان تزریق تفسیر اختصاصی."""
    if status_resolver is not None:
        return status_resolver(value)
    return item_status(value, equipment)


def duration_text(seconds):
    """تبدیل مدت‌زمان به متن فارسی."""
    seconds = max(0, int(seconds))
    days, remainder = divmod(seconds, 86400)
    hours, remainder = divmod(remainder, 3600)
    minutes, _ = divmod(remainder, 60)

    parts = []
    if days:
        parts.append("{} روز".format(days))
    if hours:
        parts.append("{} ساعت".format(hours))
    if minutes or not parts:
        parts.append("{} دقیقه".format(minutes))

    return " و ".join(parts)



def _next_confirmed_statuses(segments):
    """وضعیت معتبر بعدی هر segment را با یک پیمایش معکوس می‌سازد."""
    next_statuses = [None] * len(segments)
    next_confirmed = None

    for index in range(len(segments) - 1, -1, -1):
        next_statuses[index] = next_confirmed
        status = segments[index]["status"]
        if status != "unknown":
            next_confirmed = status

    return next_statuses


def build_intervals(item, equipment, label, start, end, baseline, records):
    """ساخت بازه‌های پیوسته با قرارداد نیمه‌باز [start, end)."""
    item_id = str(item["itemid"])
    previous = baseline.get(item_id)
    item_records = records.get(item_id, [])
    initial_failure_clock = None

    if previous and 0 <= start - int(previous[0]) <= REPORT_TIMEOUT:
        current_status = item_status(previous[1], equipment)
        segment_start = start
        estimated = current_status == "problem"
        previous_clock = int(previous[0])
    else:
        current_status = "unknown"
        segment_start = start
        estimated = True
        previous_clock = None

        if (
            item_records
            and item_status(item_records[0][1], equipment) == "problem"
        ):
            initial_failure_clock = int(item_records[0][0])

    segments = []

    def append_segment(segment_end):
        if segment_end <= segment_start:
            return
        segments.append({
            "start": segment_start,
            "end": segment_end,
            "status": current_status,
            "estimated": estimated,
        })

    for clock, value in item_records:
        clock = int(clock)

        if clock < start:
            continue
        if clock >= end:
            break

        new_status = item_status(value, equipment)

        # نمونه قبلی تا ۱۸۰ ثانیه معتبر است؛ بعد از آن وضعیت نامشخص می‌شود.
        if (
            previous_clock is not None
            and clock - previous_clock > REPORT_TIMEOUT
        ):
            valid_end = min(end, previous_clock + REPORT_TIMEOUT + 1)
            append_segment(valid_end)

            current_status = "unknown"
            segment_start = valid_end
            estimated = True

            if new_status != "unknown":
                append_segment(clock)
                current_status = new_status
                segment_start = clock
                estimated = new_status == "problem"

        elif new_status != current_status:
            was_unknown = current_status == "unknown"
            append_segment(clock)
            current_status = new_status
            segment_start = clock
            estimated = was_unknown and new_status == "problem"

        previous_clock = clock

    if previous_clock is None:
        append_segment(end)

    elif end - previous_clock > REPORT_TIMEOUT:
        valid_end = min(end, previous_clock + REPORT_TIMEOUT + 1)
        append_segment(valid_end)

        if valid_end < end:
            current_status = "unknown"
            segment_start = valid_end
            estimated = True
            append_segment(end)

    else:
        append_segment(end)

    # حفظ رویداد خرابی اولیه، بدون افزودن سلامت مصنوعی به مدت‌ها.
    if initial_failure_clock is not None:
        for segment in segments:
            if (
                segment["status"] == "problem"
                and segment["start"] == initial_failure_clock
            ):
                segment["initial_failure"] = True
                segment["initial_failure_time"] = initial_failure_clock
                break

    next_statuses = _next_confirmed_statuses(segments)
    rows = []
    for index, segment in enumerate(segments):
        status = segment["status"]
        next_status = next_statuses[index]

        if status != "problem":
            failure_state = ""
        elif next_status == "healthy":
            failure_state = "recovered"
        elif next_status in (None, "problem"):
            failure_state = "ongoing"
        elif (
            segment["end"] == end
            and previous_clock is not None
            and end - previous_clock <= REPORT_TIMEOUT
        ):
            failure_state = "ongoing"
        else:
            failure_state = "data_lost"

        duration = segment["end"] - segment["start"]

        rows.append({
            "itemid": item_id,
            "vehicle_id": str(item.get("_vehicle_id", "")),
            "vehicle_name": item.get("_vehicle_name", ""),
            "equipment": equipment,
            "equipment_label": {
                "router": "روتر",
                "nvr": "NVR",
                "camera": "دوربین",
                "wifi": "Wi-Fi",
                "overall": "سلامت کلی",
            }.get(equipment, equipment),
            "check": label,
            "status": status,
            "status_label": {
                "healthy": "سالم",
                "problem": "دارای مشکل",
                "unknown": "نامشخص",
            }[status],
            "start": segment["start"],
            "end": segment["end"],
            "start_text": format_time(segment["start"]),
            "end_text": format_time(segment["end"]),
            "duration_seconds": duration,
            "duration_text": duration_text(duration),
            "start_estimated": segment["estimated"],
            "failure_state": failure_state,
            "failure_state_label": {
                "recovered": "رفع‌شده",
                "ongoing": "ادامه‌دار",
                "data_lost": "قطع داده",
                "": "-",
            }.get(failure_state, "-"),
            "initial_failure": bool(segment.get("initial_failure")),
            "initial_failure_time": segment.get("initial_failure_time"),
        })

    return rows


def build_first_record_intervals(
    item, equipment, label, now, records, confirm_samples=1,
    status_resolver=None,
):
    """
    ساخت بازه‌ها از اولین نمونه واقعی؛ بدون ساخت وضعیت پیش از آن.

    تعداد نمونه تأییدپذیر است؛ برای هر چرخه می‌توان یک نمونه تعیین کرد.
    status_resolver امکان تفسیر اختصاصی داده را فراهم می‌کند.
    """
    item_id = str(item["itemid"])
    samples = sorted(
        [(int(clock), str(value)) for clock, value in records],
        key=lambda sample: (sample[0], sample[1]),
    )

    if not samples:
        return []

    confirm_samples = max(1, int(confirm_samples))
    segments = []

    current_status = None
    segment_start = None
    candidate_status = None
    candidate_start = None
    candidate_count = 0
    unknown_start = samples[0][0]
    previous_clock = None

    def append_segment(start, end, status):
        if start is None or end <= start:
            return
        segments.append({
            "start": start,
            "end": end,
            "status": status,
        })

    for clock, value in samples:
        if previous_clock is not None:
            if clock - previous_clock > REPORT_TIMEOUT:
                valid_end = previous_clock + REPORT_TIMEOUT + 1

                if current_status is not None:
                    append_segment(
                        segment_start, valid_end, current_status
                    )
                else:
                    append_segment(unknown_start, valid_end, resolve_item_status(None, equipment, status_resolver))

                append_segment(valid_end, clock, resolve_item_status(None, equipment, status_resolver))

                current_status = None
                segment_start = None
                candidate_status = None
                candidate_start = None
                candidate_count = 0
                unknown_start = clock

        new_status = resolve_item_status(
            value, equipment, status_resolver
        )

        if new_status == "unknown":
            candidate_status = None
            candidate_start = None
            candidate_count = 0
            previous_clock = clock
            continue

        if current_status is None:
            if candidate_status == new_status:
                candidate_count += 1
            else:
                candidate_status = new_status
                candidate_start = clock
                candidate_count = 1

            if candidate_count >= confirm_samples:
                append_segment(
                    unknown_start, candidate_start, "unknown"
                )
                current_status = new_status
                segment_start = candidate_start
                candidate_status = None
                candidate_start = None
                candidate_count = 0

        elif new_status == current_status:
            candidate_status = None
            candidate_start = None
            candidate_count = 0

        else:
            if candidate_status == new_status:
                candidate_count += 1
            else:
                candidate_status = new_status
                candidate_start = clock
                candidate_count = 1

            if candidate_count >= confirm_samples:
                append_segment(
                    segment_start, candidate_start, current_status
                )
                current_status = new_status
                segment_start = candidate_start
                candidate_status = None
                candidate_start = None
                candidate_count = 0

        previous_clock = clock

    valid_end = previous_clock + REPORT_TIMEOUT + 1
    final_end = min(int(now), valid_end)

    if current_status is not None:
        append_segment(segment_start, final_end, current_status)
    else:
        append_segment(unknown_start, final_end, resolve_item_status(None, equipment, status_resolver))

    if int(now) > valid_end:
        append_segment(valid_end, int(now), resolve_item_status(None, equipment, status_resolver))

    next_statuses = _next_confirmed_statuses(segments)
    rows = []

    for index, segment in enumerate(segments):
        status = segment["status"]
        next_status = next_statuses[index]

        if status != "problem":
            failure_state = ""
        elif next_status == "healthy":
            failure_state = "recovered"
        elif next_status in (None, "problem"):
            failure_state = "ongoing"
        elif (
            segment["end"] == int(now)
            and int(now) <= valid_end
        ):
            failure_state = "ongoing"
        else:
            failure_state = "data_lost"

        duration = segment["end"] - segment["start"]
        initial_failure = (
            index == 0 and status == "problem"
        )

        rows.append({
            "itemid": item_id,
            "vehicle_id": str(item.get("_vehicle_id", "")),
            "vehicle_name": item.get("_vehicle_name", ""),
            "equipment": equipment,
            "equipment_label": {
                "router": "روتر",
                "nvr": "NVR",
                "camera": "دوربین",
                "wifi": "Wi-Fi",
                "overall": "سلامت کلی",
            }.get(equipment, equipment),
            "check": label,
            "status": status,
            "status_label": {
                "healthy": "سالم",
                "problem": "دارای مشکل",
                "unknown": "نامشخص",
                "unstable": "ناپایدار",
                "disconnected": "قطع ارتباط",
                "monitoring_error": "خطای پایش",
            }[status],
            "start": segment["start"],
            "end": segment["end"],
            "start_text": format_time(segment["start"]),
            "end_text": format_time(segment["end"]),
            "duration_seconds": duration,
            "duration_text": duration_text(duration),
            "start_estimated": False,
            "failure_state": failure_state,
            "failure_state_label": {
                "recovered": "رفع‌شده",
                "ongoing": "ادامه‌دار",
                "data_lost": "قطع داده",
                "": "-",
            }.get(failure_state, "-"),
            "initial_failure": initial_failure,
            "initial_failure_time": (
                segment["start"] if initial_failure else None
            ),
        })

    return rows


def build_range_intervals(
    item, equipment, label, start, end, baseline, records,
    confirm_samples=1, status_resolver=None,
):
    """
    ساخت بازه‌های محدود به یک محدوده زمانی با Baseline مستقل.

    Baseline قدیمی‌تر از REPORT_TIMEOUT معتبر نیست.
    تغییر وضعیت فقط پس از تعداد نمونه متوالی تعیین‌شده تأیید می‌شود.
    """
    item_id = str(item["itemid"])
    start = int(start)
    end = int(end)
    now = end
    confirm_samples = max(1, int(confirm_samples))

    if end < start:
        raise ValueError("Interval end cannot be before start.")

    samples = sorted(
        [
            (int(clock), str(value))
            for clock, value in records.get(item_id, [])
            if start <= int(clock) < end
        ],
        key=lambda sample: (sample[0], sample[1]),
    )

    previous = baseline.get(item_id)
    baseline_status = None
    previous_clock = None

    if previous:
        baseline_clock = int(previous[0])
        if 0 <= start - baseline_clock <= REPORT_TIMEOUT:
            candidate = resolve_item_status(
                previous[1], equipment, status_resolver
            )
            if candidate in (
                "healthy", "problem", "unstable",
                "disconnected", "monitoring_error",
            ):
                baseline_status = candidate
                previous_clock = baseline_clock

    current_status = baseline_status
    segment_start = start
    candidate_status = None
    candidate_start = None
    candidate_count = 0

    segments = []

    def append_segment(segment_end, status, carried=False):
        if segment_end <= segment_start:
            return
        segments.append({
            "start": segment_start,
            "end": segment_end,
            "status": status,
            "carried_from_before": bool(carried),
        })

    carried_active = baseline_status == "problem"

    for clock, value in samples:
        if previous_clock is not None:
            if clock - previous_clock > REPORT_TIMEOUT:
                valid_end = min(end, previous_clock + REPORT_TIMEOUT + 1)

                append_segment(
                    valid_end,
                    current_status or resolve_item_status(None, equipment, status_resolver),
                    carried_active and current_status == "problem",
                )

                if valid_end < clock:
                    gap_end = min(clock, end)
                    if gap_end > valid_end:
                        segment_start = valid_end
                        append_segment(gap_end, resolve_item_status(None, equipment, status_resolver))

                current_status = None
                segment_start = clock
                carried_active = False
                candidate_status = None
                candidate_start = None
                candidate_count = 0

        new_status = resolve_item_status(value, equipment, status_resolver)

        if new_status == "unknown":
            candidate_status = None
            candidate_start = None
            candidate_count = 0
            previous_clock = clock
            continue

        if current_status is None:
            if candidate_status == new_status:
                candidate_count += 1
            else:
                candidate_status = new_status
                candidate_start = clock
                candidate_count = 1

            if candidate_count >= confirm_samples:
                # پیش از اولین نمونه تأییدشده، بدون Baseline بازه مصنوعی نساز.
                # بازه‌های unknown بعدی ناشی از شکاف داده همچنان حفظ می‌شوند.
                if baseline_status is None and not segments:
                    segment_start = candidate_start
                else:
                    append_segment(candidate_start, "unknown")

                current_status = new_status
                segment_start = candidate_start
                carried_active = False
                candidate_status = None
                candidate_start = None
                candidate_count = 0

        elif new_status == current_status:
            candidate_status = None
            candidate_start = None
            candidate_count = 0

        else:
            if candidate_status == new_status:
                candidate_count += 1
            else:
                candidate_status = new_status
                candidate_start = clock
                candidate_count = 1

            if candidate_count >= confirm_samples:
                append_segment(
                    candidate_start,
                    current_status,
                    carried_active and current_status == "problem",
                )
                current_status = new_status
                segment_start = candidate_start
                carried_active = False
                candidate_status = None
                candidate_start = None
                candidate_count = 0

        previous_clock = clock

    if previous_clock is None:
        valid_end = end
    else:
        valid_end = min(end, previous_clock + REPORT_TIMEOUT + 1)

    append_segment(
        valid_end,
        current_status or resolve_item_status(None, equipment, status_resolver),
        carried_active and current_status == "problem",
    )

    if valid_end < end:
        segment_start = valid_end
        append_segment(end, resolve_item_status(None, equipment, status_resolver))

    next_statuses = _next_confirmed_statuses(segments)
    rows = []

    for index, segment in enumerate(segments):
        status = segment["status"]
        next_status = next_statuses[index]

        if status != "problem":
            failure_state = ""
        elif next_status == "healthy":
            failure_state = "recovered"
        elif next_status in (None, "problem"):
            failure_state = "ongoing"
        elif segment["end"] == now and previous_clock is not None and (
            now - previous_clock <= REPORT_TIMEOUT
        ):
            failure_state = "ongoing"
        else:
            failure_state = "data_lost"

        duration = segment["end"] - segment["start"]
        initial_failure = (
            index == 0
            and status == "problem"
            and not segment["carried_from_before"]
        )

        rows.append({
            "itemid": item_id,
            "vehicle_id": str(item.get("_vehicle_id", "")),
            "vehicle_name": item.get("_vehicle_name", ""),
            "equipment": equipment,
            "equipment_label": {
                "router": "روتر",
                "nvr": "NVR",
                "camera": "دوربین",
                "wifi": "Wi-Fi",
                "overall": "سلامت کلی",
            }.get(equipment, equipment),
            "check": label,
            "status": status,
            "status_label": {
                "healthy": "سالم",
                "problem": "دارای مشکل",
                "unknown": "نامشخص",
                "unstable": "ناپایدار",
                "disconnected": "قطع ارتباط",
                "monitoring_error": "خطای پایش",
            }[status],
            "start": segment["start"],
            "end": segment["end"],
            "start_text": format_time(segment["start"]),
            "end_text": format_time(segment["end"]),
            "duration_seconds": duration,
            "duration_text": duration_text(duration),
            "start_estimated": initial_failure or segment["carried_from_before"],
            "failure_state": failure_state,
            "failure_state_label": {
                "recovered": "رفع‌شده",
                "ongoing": "ادامه‌دار",
                "data_lost": "قطع داده",
                "": "-",
            }.get(failure_state, "-"),
            "initial_failure": initial_failure,
            "initial_failure_time": (
                segment["start"] if initial_failure else None
            ),
            "carried_from_before": segment["carried_from_before"],
        })

    return rows
