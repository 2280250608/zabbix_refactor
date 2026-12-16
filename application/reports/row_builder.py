# -*- coding: utf-8 -*-
"""
مسئولیت: تبدیل بازه‌های وضعیت تجهیزات به ردیف‌های نهایی گزارش.

این ماژول مستقل از دریافت History و مدیریت Cache است.
"""

import heapq
from itertools import groupby

from application.reports.interval_builder import format_time
from application.reports.transition_builder import equipment_issue_text


def build_report_rows(
    selected_items,
    baselines,
    records_by_item,
    intervals_by_item,
    start,
    end,
    status_filter,
    status_labels,
    is_router_loss_item,
    last_data_clocks=None,
    offset=0,
    limit=None,
    return_total=False,
):
    """ساخت گزارش با ادغام جریان‌های مرتب‌شده و نگهداری پنجره درخواستی."""

    def row_sort_key(row):
        return (
            row.get("_sort", -1),
            row.get("vehicle_id", ""),
            row.get("equipment", ""),
            row.get("itemid", ""),
        )

    def iter_item_rows(item):
        item_id = str(item["itemid"])
        records = (records_by_item or {}).get(item_id, [])
        baseline = baselines.get(item_id)
        item_rows = intervals_by_item.get(item_id, [])

        try:
            lastclock = int(item.get("lastclock") or 0)
        except (TypeError, ValueError):
            lastclock = 0

        last_data_clock = lastclock
        if last_data_clock <= 0:
            if last_data_clocks is not None:
                last_data_clock = int(
                    last_data_clocks.get(item_id, 0) or 0
                )
            else:
                clocks = [int(record[0]) for record in records]
                if baseline:
                    clocks.append(int(baseline[0]))
                last_data_clock = max(clocks, default=0)

        if not baseline and last_data_clock <= 0:
            missing_status = (
                "monitoring_error"
                if is_router_loss_item(item)
                else "unknown"
            )
            if status_filter and status_filter != missing_status:
                return

            equipment = item["_equipment"]
            check_label = item["_check_label"]
            equipment_label = {
                "router": "روتر",
                "nvr": "NVR",
                "camera": "دوربین",
                "wifi": "Wi-Fi",
            }.get(equipment, equipment)

            yield {
                "itemid": item_id,
                "vehicle_id": item["_vehicle_id"],
                "vehicle_name": item["_vehicle_name"],
                "equipment": equipment,
                "equipment_label": equipment_label,
                "check": check_label,
                "status": missing_status,
                "status_label": status_labels[missing_status],
                "start": None,
                "end": None,
                "start_text": None,
                "end_text": None,
                "duration_seconds": None,
                "duration_text": None,
                "start_estimated": False,
                "failure_state": "",
                "failure_state_label": "-",
                "initial_failure": False,
                "initial_failure_time": None,
                "description": (
                    "داده معتبر برای پایش Ping روتر در History زبیکس وجود ندارد؛ "
                    "این وضعیت به معنی قطع ارتباط شبکه نیست."
                    if missing_status == "monitoring_error"
                    else "برای این آیتم هیچ رکوردی در History زبیکس وجود ندارد."
                ),
                "last_data_text": None,
                "router_dependency": False,
                "_sort": -1,
            }
            return

        last_data_text = (
            format_time(last_data_clock) if last_data_clock > 0 else None
        )

        # جریان اصلی صعودی است؛ گروه‌های هم‌زمان را معکوس نمی‌کنیم
        # تا ترتیب پایدار تولید ردیف‌ها حفظ شود.
        def iter_rows_descending():
            reversed_rows = reversed(item_rows)
            for _, group in groupby(
                reversed_rows,
                key=lambda row: row["start"],
            ):
                same_start_rows = list(group)
                yield from reversed(same_start_rows)

        for source_row in iter_rows_descending():
            if source_row["end"] <= start or source_row["start"] >= end:
                continue
            if status_filter and source_row["status"] != status_filter:
                continue

            row = dict(source_row)
            row["last_data_text"] = last_data_text
            if row["status"] == "severe_network_instability":
                row["description"] = row.get("description") or (
                    "ناپایداری شدید شبکه بر اساس تاریخچه پنج نمونه Ping تشخیص داده شد."
                )
            else:
                row["description"] = equipment_issue_text(row)

            if row.get("router_dependency"):
                if row.get("router_dependency_status") == "unstable":
                    row["description"] = (
                        "به علت ناپایداری ارتباط روتر، وضعیت این تجهیز "
                        "قابل ارزیابی نیست."
                    )
                else:
                    row["description"] = (
                        "به علت قطع ارتباط روتر، وضعیت این تجهیز "
                        "قابل ارزیابی نیست."
                    )

            row["_sort"] = row["start"]
            yield row

    streams = [
        iter(iter_item_rows(item))
        for item in selected_items
    ]

    merged_rows = heapq.merge(
        *streams,
        key=row_sort_key,
        reverse=True,
    )

    try:
        offset = max(0, int(offset))
    except (TypeError, ValueError):
        raise ValueError("offset must be a non-negative integer")

    if limit is not None:
        try:
            limit = int(limit)
        except (TypeError, ValueError):
            raise ValueError("limit must be a non-negative integer")
        if limit < 0:
            raise ValueError("limit must be a non-negative integer")

    total = 0
    window_rows = []

    for row in merged_rows:
        if total >= offset and (
            limit is None or len(window_rows) < limit
        ):
            row.pop("_sort", None)
            window_rows.append(row)

        total += 1

    if return_total:
        return window_rows, total

    return window_rows
