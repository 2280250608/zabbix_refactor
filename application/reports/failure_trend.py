# -*- coding: utf-8 -*-
"""تجمیع گزارش بازه‌ای تجهیزات به روند روزانه خرابی‌ها."""

from collections import defaultdict
from datetime import datetime, timedelta


WEEKDAYS_FA = [
    "دوشنبه", "سه‌شنبه", "چهارشنبه", "پنجشنبه",
    "جمعه", "شنبه", "یکشنبه",
]


def _is_night(timestamp):
    hour = datetime.fromtimestamp(timestamp).hour
    return hour >= 22 or hour < 7


def build_failure_trend(report, now):
    """ساخت خروجی سازگار با قرارداد قدیمی /api/failure-trend."""
    now = int(now)
    today = datetime.fromtimestamp(now).date()
    first_day = today - timedelta(days=6)

    days = []
    day_state = {}

    for offset in range(7):
        current_date = first_day + timedelta(days=offset)
        day_start = int(datetime.combine(
            current_date, datetime.min.time()
        ).timestamp())
        day_end = int(datetime.combine(
            current_date + timedelta(days=1),
            datetime.min.time(),
        ).timestamp())

        day = {
            "date": current_date.isoformat(),
            "label": WEEKDAYS_FA[current_date.weekday()],
            "date_label": current_date.strftime("%m/%d"),
            "failures": 0,
            "recoveries": 0,
            "confirmed_failures": 0,
            "confirmed_recoveries": 0,
            "problem_equipment": 0,
            "problem_vehicles": 0,
            "carried_failures": 0,
        }
        days.append(day)
        day_state[current_date.isoformat()] = {
            "start": day_start,
            "end": day_end,
            "equipment": set(),
            "vehicles": set(),
            "carried": set(),
        }

    rows_by_item = defaultdict(list)
    for row in report.get("rows") or []:
        item_id = str(row.get("itemid", ""))
        if item_id:
            rows_by_item[item_id].append(row)

    for item_rows in rows_by_item.values():
        item_rows.sort(key=lambda row: (
            int(row.get("start") or 0),
            int(row.get("end") or 0),
        ))

    total_failures = 0
    total_recoveries = 0
    long_failures = 0
    long_recoveries = 0
    open_problems = 0

    for item_id, item_rows in rows_by_item.items():
        if not item_rows:
            continue

        vehicle_id = str(item_rows[0].get("vehicle_id") or "")

        # شمارش تجهیزات و خودروهای دارای مشکل در هر روز
        for row in item_rows:
            if row.get("status") != "problem":
                continue

            row_start = int(row.get("start") or 0)
            row_end = int(row.get("end") or 0)
            for state in day_state.values():
                if row_start < state["end"] and row_end > state["start"]:
                    state["equipment"].add(item_id)
                    if vehicle_id:
                        state["vehicles"].add(vehicle_id)

        # بازسازی رخدادها؛ وضعیت unknown رخداد فعال را نمی‌بندد.
        item_events = []
        current_event = None

        for row in item_rows:
            status = row.get("status")
            row_start = int(row.get("start") or 0)
            row_end = int(row.get("end") or 0)

            if status == "unknown":
                if current_event is not None:
                    current_event["last_observed_end"] = max(
                        current_event["last_observed_end"], row_end
                    )
                continue

            if status == "problem":
                if current_event is None:
                    current_event = {
                        "start": row_start,
                        "last_problem_end": row_end,
                        "last_observed_end": row_end,
                        "problem_seconds": 0,
                        "recovered": False,
                        "recovery_time": None,
                        "carried_from_before": bool(
                            row.get("carried_from_before")
                        ),
                    }

                current_event["problem_seconds"] += max(
                    0, row_end - row_start
                )
                current_event["last_problem_end"] = row_end
                current_event["last_observed_end"] = max(
                    current_event["last_observed_end"], row_end
                )

            elif status == "healthy" and current_event is not None:
                current_event["recovered"] = True
                current_event["recovery_time"] = row_start
                item_events.append(current_event)
                current_event = None

        if current_event is not None:
            item_events.append(current_event)

        last_row = item_rows[-1]

        for event in item_events:
            event_start = int(event["start"])
            event_end = int(
                event["recovery_time"]
                if event["recovered"]
                else event["last_observed_end"]
            )

            start_date = datetime.fromtimestamp(event_start).date().isoformat()
            end_date = datetime.fromtimestamp(event_end).date().isoformat()

            end_is_night = _is_night(event_end)
            if event["carried_from_before"]:
                # زمان شروع واقعی خارج از بازه است و معلوم نیست؛
                # فقط مدت مشاهده‌شده داخل بازه ملاک تأیید است.
                confirmed = event["problem_seconds"] >= 3600
            else:
                start_is_night = _is_night(event_start)
                confirmed = (
                    event["problem_seconds"] >= 3600
                    and not (start_is_night and end_is_night)
                )

            if not event["carried_from_before"] and start_date in day_state:
                days_index = (
                    datetime.fromtimestamp(event_start).date() - first_day
                ).days
                days[days_index]["failures"] += 1
                total_failures += 1

            if event["recovered"]:
                if end_date in day_state:
                    days_index = (datetime.fromtimestamp(event_end).date() - first_day).days
                    days[days_index]["recoveries"] += 1
                    total_recoveries += 1

            if confirmed:
                long_failures += 1
                if start_date in day_state:
                    days_index = (datetime.fromtimestamp(event_start).date() - first_day).days
                    days[days_index]["confirmed_failures"] += 1

                if event["recovered"]:
                    long_recoveries += 1
                    if end_date in day_state:
                        days_index = (datetime.fromtimestamp(event_end).date() - first_day).days
                        days[days_index]["confirmed_recoveries"] += 1

            if (
                not event["recovered"]
                and event is item_events[-1]
                and last_row.get("status") in ("problem", "unknown")
                and int(last_row.get("end") or 0) >= event_start
            ):
                open_problems += 1

            for state in day_state.values():
                started_before_day = event_start < state["start"]
                clipped_at_window_start = (
                    event["carried_from_before"]
                    and event_start <= state["start"]
                )
                if (
                    (started_before_day or clipped_at_window_start)
                    and event_end > state["start"]
                ):
                    state["carried"].add((item_id, event_start))

    for index, day in enumerate(days):
        state = day_state[day["date"]]
        day["problem_equipment"] = len(state["equipment"])
        day["problem_vehicles"] = len(state["vehicles"])
        day["carried_failures"] = len(state["carried"])

    return {
        "days": days,
        "generated_at": now,
        "vehicle_count": len(report.get("vehicle_options") or []),
        "item_count": len(rows_by_item),
        "problem_events": total_failures,
        "recovery_events": total_recoveries,
        "open_problems": open_problems,
        "long_failures": long_failures,
        "long_recoveries": long_recoveries,
        "truncated": bool(report.get("truncated", False)),
    }
