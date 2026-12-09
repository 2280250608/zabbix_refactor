# -*- coding: utf-8 -*-
"""
مسئولیت: تهیه گزارش بازه‌ای وضعیت تجهیزات ناوگان.

وظایف:
- دریافت Hostها و Itemهای گروه خودروها
- اعمال فیلترهای خودرو، تجهیز و وضعیت
- تبدیل History به بازه‌های وضعیت
- اعمال وابستگی وضعیت تجهیزات به روتر

وابستگی‌ها:
- ReportRepository و HostRepository
- توابع مستقل تعریف تجهیز، بازه‌سازی و پردازش انتقال وضعیت

محدودیت:
- فقط خواندن اطلاعات Zabbix
- بدون ارسال اعلان یا تغییر اطلاعات Zabbix
"""

import time
from datetime import datetime

from application.reports.check_definition import check_definition
from application.reports.interval_builder import (
    REPORT_TIMEOUT,
    build_first_record_intervals,
    build_range_intervals,
    format_time,
)
from application.reports.transition_builder import (
    apply_router_dependency,
    equipment_filter_matches,
    equipment_issue_text,
)


STATUS_LABELS = {
    "healthy": "سالم",
    "problem": "دارای مشکل",
    "unknown": "نامشخص",
}


def _param(params, name):
    """خواندن پارامتر با پشتیبانی از مقادیر چندتایی رابط HTTP."""
    value = (params or {}).get(name, "")

    if isinstance(value, (list, tuple)):
        value = value[0] if value else ""

    return value or ""


def _local_timestamp(value):
    """تبدیل تاریخ ورودی به timestamp محلی."""
    if isinstance(value, datetime):
        parsed = value
    else:
        text = str(value).strip()
        if not text:
            return None

        try:
            parsed = datetime.fromisoformat(text.replace("Z", "+00:00"))
        except ValueError:
            parsed = None
            for date_format in (
                "%Y-%m-%d %H:%M:%S",
                "%Y-%m-%d %H:%M",
                "%Y-%m-%d",
            ):
                try:
                    parsed = datetime.strptime(text, date_format)
                    break
                except ValueError:
                    continue

            if parsed is None:
                raise ValueError("فرمت تاریخ گزارش معتبر نیست.")

    if parsed.tzinfo is not None:
        parsed = parsed.astimezone().replace(tzinfo=None)

    return int(parsed.timestamp())


class HealthReportService:
    """سرویس گزارش بازه‌ای سلامت تجهیزات."""

    def __init__(self, host_repository, report_repository, clock=None):
        self.host_repository = host_repository
        self.report_repository = report_repository
        self.clock = clock or time.time

    @staticmethod
    def _empty_result(vehicle_options, now):
        return {
            "mode": "status_segments",
            "rows": [],
            "vehicle_options": vehicle_options,
            "generated_at": format_time(now),
            "truncated": False,
            "data_timeout_seconds": REPORT_TIMEOUT,
        }

    def get_status_segment_report(self, params=None):
        """ساخت گزارش بازه‌ای با حفظ قرارداد خروجی نسخه قدیمی."""
        now = int(self.clock())

        start = _local_timestamp(_param(params, "from"))
        end = _local_timestamp(_param(params, "to"))

        if start is None and end is None:
            start = int(
                datetime.fromtimestamp(now)
                .replace(hour=0, minute=0, second=0, microsecond=0)
                .timestamp()
            )
            end = now
        elif start is None:
            start = max(0, end - 60)
        elif end is None:
            end = now

        if end < start:
            raise ValueError("زمان پایان گزارش نمی‌تواند قبل از زمان شروع باشد.")

        vehicle_filter = str(_param(params, "vehicle_id") or _param(params, "vehicle")).strip()
        equipment_filter = str(_param(params, "equipment")).strip()
        status_filter = str(_param(params, "status")).strip()

        fleet_hosts = self.host_repository.get_hosts_by_group()

        vehicle_options = [
            {
                "id": str(host.get("host", "")),
                "name": str(host.get("name") or host.get("host") or ""),
            }
            for host in fleet_hosts
        ]

        if not fleet_hosts:
            return self._empty_result(vehicle_options, now)

        host_by_id = {
            str(host.get("hostid")): host
            for host in fleet_hosts
        }

        if vehicle_filter:
            fleet_hosts = [
                host for host in fleet_hosts
                if str(host.get("host", "")) == vehicle_filter
            ]

        if not fleet_hosts:
            return self._empty_result(vehicle_options, now)

        host_ids = [
            str(host["hostid"])
            for host in fleet_hosts
        ]

        items = self.report_repository.get_report_items(host_ids)
        selected_items = []

        for item in items:
            definition = check_definition(item)
            if not definition:
                continue

            equipment, check_label = definition

            # گزارش بازه‌ای فقط وضعیت تجهیزات را نمایش می‌دهد.
            if equipment == "overall":
                continue

            item["_equipment"] = equipment
            item["_check_label"] = check_label

            host = host_by_id.get(str(item.get("hostid")), {})
            item["_vehicle_id"] = str(host.get("host", ""))
            item["_vehicle_name"] = str(
                host.get("name") or host.get("host") or ""
            )

            if not equipment_filter_matches(item, equipment_filter):
                continue

            try:
                value_type = int(item.get("value_type"))
            except (TypeError, ValueError):
                continue

            if value_type not in (0, 3):
                continue

            selected_items.append(item)

        if not selected_items:
            return self._empty_result(vehicle_options, now)

        records_by_item, _, truncated = (
            self.report_repository.get_items_history_from_first(
                selected_items, now
            )
        )

        intervals_by_item = {}

        for item in selected_items:
            item_id = str(item["itemid"])
            records = records_by_item.get(item_id, [])

            if not records:
                intervals_by_item[item_id] = []
                continue

            check_label = item.get("_check_label", "")
            is_ping_check = (
                check_label in ("Ping روتر", "Ping دستگاه NVR")
                or (
                    item.get("_equipment") == "camera"
                    and check_label.endswith(" - Ping")
                )
            )

            intervals_by_item[item_id] = build_first_record_intervals(
                item=item,
                equipment=item["_equipment"],
                label=check_label,
                now=now,
                records=records,
                confirm_samples=3 if is_ping_check else 1,
            )

        apply_router_dependency(selected_items, intervals_by_item)

        rows = []

        for item in selected_items:
            item_id = str(item["itemid"])
            records = records_by_item.get(item_id, [])
            item_rows = intervals_by_item.get(item_id, [])

            if not records:
                if status_filter and status_filter != "unknown":
                    continue

                equipment = item["_equipment"]
                check_label = item["_check_label"]
                equipment_label = {
                    "router": "روتر",
                    "nvr": "NVR",
                    "camera": "دوربین",
                    "wifi": "Wi-Fi",
                }.get(equipment, equipment)

                rows.append({
                    "itemid": item_id,
                    "vehicle_id": item["_vehicle_id"],
                    "vehicle_name": item["_vehicle_name"],
                    "equipment": equipment,
                    "equipment_label": equipment_label,
                    "check": check_label,
                    "status": "unknown",
                    "status_label": STATUS_LABELS["unknown"],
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
                        "برای این آیتم هیچ رکوردی در History زبیکس وجود ندارد."
                    ),
                    "last_data_text": None,
                    "router_dependency": False,
                    "_sort": -1,
                })
                continue

            last_data_text = format_time(
                max(records, key=lambda record: int(record[0]))[0]
            )

            for row in item_rows:
                if row["end"] <= start or row["start"] >= end:
                    continue

                if status_filter and row["status"] != status_filter:
                    continue

                row = dict(row)
                row["last_data_text"] = last_data_text
                row["description"] = equipment_issue_text(row)

                if row.get("router_dependency"):
                    row["description"] = (
                        "به علت قطع ارتباط روتر، وضعیت این تجهیز "
                        "قابل تشخیص نیست."
                    )

                row["_sort"] = row["start"]
                rows.append(row)

        if status_filter == "unknown":
            rows = [
                row for row in rows
                if row.get("status") == "unknown"
            ]
        elif status_filter in ("healthy", "problem"):
            rows = [
                row for row in rows
                if row.get("status") == status_filter
            ]

        rows.sort(
            key=lambda row: (
                row.get("_sort", -1),
                row.get("vehicle_id", ""),
                row.get("equipment", ""),
                row.get("itemid", ""),
            ),
            reverse=True,
        )

        for row in rows:
            row.pop("_sort", None)

        return {
            "mode": "status_segments",
            "range": {
                "from": start,
                "to": end,
                "from_text": format_time(start),
                "to_text": format_time(end),
            },
            "rows": rows,
            "vehicle_options": vehicle_options,
            "generated_at": format_time(now),
            "truncated": truncated,
            "data_timeout_seconds": REPORT_TIMEOUT,
        }


    def get_failure_trend_report(self, start, end):
        """ساخت گزارش روند با History محدود و Baseline مستقل هر Item."""
        start, end = int(start), int(end)
        now = int(self.clock())

        if end < start:
            raise ValueError("زمان پایان روند نمی‌تواند قبل از شروع باشد.")

        fleet_hosts = self.host_repository.get_hosts_by_group()
        vehicle_options = [
            {
                "id": str(host.get("host", "")),
                "name": str(host.get("name") or host.get("host") or ""),
            }
            for host in fleet_hosts
        ]

        result = {
            "mode": "failure_trend_segments",
            "range": {
                "from": start,
                "to": end,
                "from_text": format_time(start),
                "to_text": format_time(end),
            },
            "rows": [],
            "vehicle_options": vehicle_options,
            "generated_at": format_time(now),
            "truncated": False,
            "data_timeout_seconds": REPORT_TIMEOUT,
        }

        if not fleet_hosts:
            return result

        host_by_id = {
            str(host.get("hostid")): host for host in fleet_hosts
        }
        host_ids = [str(host["hostid"]) for host in fleet_hosts]
        items = self.report_repository.get_report_items(host_ids)
        selected_items = []

        for item in items:
            definition = check_definition(item)
            if not definition:
                continue

            equipment, check_label = definition
            if equipment == "overall":
                continue

            try:
                value_type = int(item.get("value_type"))
            except (TypeError, ValueError):
                continue
            if value_type not in (0, 3):
                continue

            item["_equipment"] = equipment
            item["_check_label"] = check_label
            host = host_by_id.get(str(item.get("hostid")), {})
            item["_vehicle_id"] = str(host.get("host", ""))
            item["_vehicle_name"] = str(
                host.get("name") or host.get("host") or ""
            )
            selected_items.append(item)

        if not selected_items:
            return result

        baselines, records_by_item, _, truncated = (
            self.report_repository.get_items_history_for_range(
                selected_items, start, end
            )
        )

        intervals_by_item = {}
        last_data_by_item = {}

        for item in selected_items:
            item_id = str(item["itemid"])
            records = records_by_item.get(item_id, [])
            baseline = baselines.get(item_id)
            check_label = item["_check_label"]

            is_ping = (
                check_label in ("Ping روتر", "Ping دستگاه NVR")
                or (
                    item["_equipment"] == "camera"
                    and check_label.endswith(" - Ping")
                )
            )

            intervals_by_item[item_id] = build_range_intervals(
                item=item,
                equipment=item["_equipment"],
                label=check_label,
                start=start,
                end=end,
                baseline={item_id: baseline} if baseline else {},
                records={item_id: records},
                confirm_samples=3 if is_ping else 1,
            )

            clocks = [int(record[0]) for record in records]
            if baseline:
                clocks.append(int(baseline[0]))
            last_data_by_item[item_id] = (
                format_time(max(clocks)) if clocks else None
            )

        apply_router_dependency(selected_items, intervals_by_item)

        rows = []
        for item in selected_items:
            item_id = str(item["itemid"])
            for original in intervals_by_item.get(item_id, []):
                row = dict(original)
                row["last_data_text"] = last_data_by_item[item_id]
                row["description"] = equipment_issue_text(row)

                if row.get("router_dependency"):
                    row["description"] = (
                        "به علت قطع ارتباط روتر، وضعیت این تجهیز "
                        "قابل تشخیص نیست."
                    )
                rows.append(row)

        rows.sort(key=lambda row: (
            int(row.get("start") or 0),
            row.get("vehicle_id", ""),
            row.get("equipment", ""),
            row.get("itemid", ""),
        ))

        result["rows"] = rows
        result["truncated"] = bool(truncated)
        return result


def get_status_segment_report(
    params=None,
    host_repository=None,
    report_repository=None,
    clock=None,
):
    """تابع سازگاری برای استفاده مستقیم و آزمون‌های واحد."""
    if host_repository is None or report_repository is None:
        raise ValueError("Report repositories must be provided.")

    service = HealthReportService(
        host_repository=host_repository,
        report_repository=report_repository,
        clock=clock,
    )
    return service.get_status_segment_report(params)
