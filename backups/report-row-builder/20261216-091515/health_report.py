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

import logging
import time
from datetime import datetime

from application.reports.report_cache import TTLReportCache
from infrastructure.zabbix.request_metrics import (
    collect_api_metrics,
    get_active_metrics,
)

logger = logging.getLogger('fleet_monitoring.reports')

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
    "unstable": "ناپایدار",
    "disconnected": "قطع ارتباط",
    "monitoring_error": "خطای پایش",
}


def router_loss_status(value):
    """تبدیل درصد افت بسته روتر به وضعیت مستقل شبکه یا خطای پایش."""
    try:
        loss = float(value)
    except (TypeError, ValueError):
        return "monitoring_error"

    if loss < 0 or loss > 100:
        return "monitoring_error"
    if loss <= 2:
        return "healthy"
    if loss <= 98:
        return "unstable"
    return "disconnected"


def _is_router_loss_item(item):
    return (
        item.get("_equipment") == "router"
        and item.get("_check_label") == "Ping روتر"
    )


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
        self._status_report_cache = TTLReportCache(
            ttl_seconds=60,
            max_entries=8,
            max_rows=60000,
        )

    @staticmethod
    def _empty_result(vehicle_options, now, page=1, page_size=10):
        return {
            "mode": "status_segments",
            "rows": [],
            "vehicle_options": vehicle_options,
            "generated_at": format_time(now),
            "truncated": False,
            "data_timeout_seconds": REPORT_TIMEOUT,
            "pagination": {
                "page": page,
                "page_size": page_size,
                "total": 0,
                "total_pages": 1,
            },
        }

    def get_status_segment_report(self, params=None):
        """اجرای گزارش همراه با اندازه‌گیری سربار و درخواست‌های Zabbix."""
        started = time.perf_counter()
        with collect_api_metrics() as metrics:
            try:
                result = self._build_status_segment_report(params)
            except Exception as error:
                metrics.failed = True
                logger.exception(
                    "status_report failed: error_type=%s error=%s",
                    type(error).__name__,
                    error,
                )
                raise
            finally:
                elapsed_ms = (time.perf_counter() - started) * 1000
                methods = ",".join(
                    "%s:%s" % (name, count)
                    for name, count in sorted(metrics.api_methods.items())
                ) or "-"
                logger.info(
                    "status_report cache=%s total_ms=%.1f api_calls=%d "
                    "api_ms=%.1f api_methods=%s history_records=%d "
                    "selected_items=%d rows=%d truncated=%s failed=%s",
                    "hit" if metrics.cache_hit else "miss",
                    elapsed_ms,
                    metrics.api_calls,
                    metrics.api_time_ms,
                    methods,
                    metrics.history_records,
                    metrics.selected_items,
                    (
                        result.get("pagination", {}).get("total", 0)
                        if "result" in locals() and isinstance(result, dict)
                        else 0
                    ),
                    (
                        result.get("truncated", False)
                        if "result" in locals() and isinstance(result, dict)
                        else False
                    ),
                    metrics.failed,
                )
        return result

    def _build_status_segment_report(self, params=None):
        """ساخت گزارش بازه‌ای با History محدود و صفحه‌بندی سمت سرور."""
        now = int(self.clock())

        page = int(_param(params, "page") or 1)
        page_size = int(_param(params, "page_size") or 10)
        if page < 1 or page > 1000000:
            raise ValueError("شماره صفحه معتبر نیست.")
        if page_size < 1 or page_size > 500:
            raise ValueError("اندازه صفحه باید بین 1 و 500 باشد.")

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

        vehicle_filter = str(
            _param(params, "vehicle_id") or _param(params, "vehicle")
        ).strip()
        equipment_filter = str(_param(params, "equipment")).strip()
        status_filter = str(_param(params, "status")).strip()

        # صفحه و اندازه صفحه عمداً در کلید نیستند؛ همه صفحات
        # یک فیلتر و بازه از یک snapshot محاسبه‌شده استفاده می‌کنند.
        cache_end = (
            end
            if _param(params, "to")
            else "live"
        )
        cache_key = (
            start,
            cache_end,
            vehicle_filter,
            equipment_filter,
            status_filter,
        )
        cached = self._status_report_cache.get_page(
            cache_key,
            page,
            page_size,
        )
        if cached is not None:
            metrics = get_active_metrics()
            if metrics is not None:
                metrics.cache_hit = True
            return cached

        fleet_hosts = self.host_repository.get_hosts_by_group()
        vehicle_options = [
            {
                "id": str(host.get("host", "")),
                "name": str(host.get("name") or host.get("host") or ""),
            }
            for host in fleet_hosts
        ]

        if not fleet_hosts:
            return self._empty_result(vehicle_options, now, page, page_size)

        host_by_id = {
            str(host.get("hostid")): host for host in fleet_hosts
        }

        if vehicle_filter:
            fleet_hosts = [
                host for host in fleet_hosts
                if str(host.get("host", "")) == vehicle_filter
            ]

        if not fleet_hosts:
            return self._empty_result(vehicle_options, now, page, page_size)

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

            if value_type in (0, 3):
                selected_items.append(item)

        metrics = get_active_metrics()
        if metrics is not None:
            metrics.selected_items = len(selected_items)

        if not selected_items:
            return self._empty_result(vehicle_options, now, page, page_size)

        baselines, records_by_item, _, truncated = (
            self.report_repository.get_items_history_for_range(
                selected_items,
                start,
                end,
                baseline_window=REPORT_TIMEOUT,
            )
        )

        metrics = get_active_metrics()
        if metrics is not None:
            metrics.history_records = sum(
                len(records) for records in records_by_item.values()
            )

        intervals_by_item = {}
        for item in selected_items:
            item_id = str(item["itemid"])
            intervals_by_item[item_id] = build_range_intervals(
                item=item,
                equipment=item["_equipment"],
                label=item["_check_label"],
                start=start,
                end=end,
                baseline=baselines,
                records=records_by_item,
                confirm_samples=1,
                status_resolver=(
                    router_loss_status if _is_router_loss_item(item) else None
                ),
            )

        # وابستگی روتر باید قبل از فیلتر و صفحه‌بندی اعمال شود.
        apply_router_dependency(selected_items, intervals_by_item)

        page_candidates = []
        sequence = 0

        def add_row(row):
            nonlocal sequence

            sort_key = (
                row.get("_sort", -1),
                row.get("vehicle_id", ""),
                row.get("equipment", ""),
                row.get("itemid", ""),
            )
            page_candidates.append((sort_key, -sequence, row))
            sequence += 1

        for item in selected_items:
            item_id = str(item["itemid"])
            records = records_by_item.get(item_id, [])
            baseline = baselines.get(item_id)
            item_rows = intervals_by_item.get(item_id, [])

            try:
                lastclock = int(item.get("lastclock") or 0)
            except (TypeError, ValueError):
                lastclock = 0

            # فقط آیتمی که قطعاً هیچ سابقه‌ای ندارد، ردیف بدون بازه می‌گیرد.
            if not records and not baseline and lastclock <= 0:
                missing_status = (
                    "monitoring_error"
                    if _is_router_loss_item(item)
                    else "unknown"
                )
                if status_filter and status_filter != missing_status:
                    continue

                equipment = item["_equipment"]
                check_label = item["_check_label"]
                equipment_label = {
                    "router": "روتر",
                    "nvr": "NVR",
                    "camera": "دوربین",
                    "wifi": "Wi-Fi",
                }.get(equipment, equipment)

                add_row({
                    "itemid": item_id,
                    "vehicle_id": item["_vehicle_id"],
                    "vehicle_name": item["_vehicle_name"],
                    "equipment": equipment,
                    "equipment_label": equipment_label,
                    "check": check_label,
                    "status": missing_status,
                    "status_label": STATUS_LABELS[missing_status],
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
                })
                continue

            last_data_clock = lastclock
            if last_data_clock <= 0:
                clocks = [int(record[0]) for record in records]
                if baseline:
                    clocks.append(int(baseline[0]))
                last_data_clock = max(clocks, default=0)

            last_data_text = (
                format_time(last_data_clock) if last_data_clock > 0 else None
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
                add_row(row)

        ordered_candidates = sorted(
            page_candidates,
            key=lambda entry: (entry[0], entry[1]),
            reverse=True,
        )
        all_rows = [entry[2] for entry in ordered_candidates]
        for row in all_rows:
            row.pop("_sort", None)

        total = len(all_rows)
        total_pages = max(1, (total + page_size - 1) // page_size)
        page = min(page, total_pages)
        offset = (page - 1) * page_size

        result = {
            "mode": "status_segments",
            "range": {
                "from": start,
                "to": end,
                "from_text": format_time(start),
                "to_text": format_time(end),
            },
            "rows": all_rows,
            "vehicle_options": vehicle_options,
            "generated_at": format_time(now),
            "truncated": truncated,
            "data_timeout_seconds": REPORT_TIMEOUT,
            "pagination": {
                "page": page,
                "page_size": page_size,
                "total": total,
                "total_pages": total_pages,
            },
        }
        self._status_report_cache.set(cache_key, result)

        result["rows"] = all_rows[offset:offset + page_size]
        return result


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
                confirm_samples=1,
                status_resolver=(
                    router_loss_status if _is_router_loss_item(item) else None
                ),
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
