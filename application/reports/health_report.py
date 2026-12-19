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
    duration_text,
)
from application.reports.row_builder import build_report_rows
from application.reports.streaming_report_processor import (
    StreamingReportProcessor,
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
    "severe_network_instability": "ناپایداری شدید شبکه",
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
        page = 1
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

        baselines, baseline_truncated = (
            self.report_repository.get_recent_baselines(
                selected_items,
                start,
                window_seconds=REPORT_TIMEOUT,
            )
        )

        streaming_processor = StreamingReportProcessor(
            report_repository=self.report_repository,
            items=selected_items,
            start=start,
            end=end,
            baselines=baselines,
            confirm_samples=1,
            status_resolver_for_item=(
                lambda item: (
                    router_loss_status if _is_router_loss_item(item) else None
                )
            ),
        )
        intervals_by_item, history_truncated = streaming_processor.run()
        truncated = baseline_truncated or history_truncated

        metrics = get_active_metrics()
        if metrics is not None:
            metrics.history_records = streaming_processor.history_record_count

        # وابستگی روتر باید قبل از فیلتر و صفحه‌بندی اعمال شود.
        apply_router_dependency(selected_items, intervals_by_item)

        # رخداد شدید مستقل است و بر وضعیت تجهیزات پایین‌دست اثر ندارد.
        for item_id, events in streaming_processor.severe_network_events.items():
            item = streaming_processor.items_by_id[item_id]
            target_rows = intervals_by_item[item_id]
            for event in events:
                event_start = int(event["start"])
                event_end = int(event["end"])
                duration = max(0, event_end - event_start)
                target_rows.append({
                    "itemid": item_id,
                    "vehicle_id": str(item.get("_vehicle_id", "")),
                    "vehicle_name": item.get("_vehicle_name", ""),
                    "equipment": "router",
                    "equipment_label": "روتر",
                    "check": "Ping روتر",
                    "status": "severe_network_instability",
                    "status_label": STATUS_LABELS["severe_network_instability"],
                    "start": event_start,
                    "end": event_end,
                    "start_text": format_time(event_start),
                    "end_text": format_time(event_end),
                    "duration_seconds": duration,
                    "duration_text": duration_text(duration),
                    "start_estimated": False,
                    "failure_state": "severe",
                    "failure_state_label": "تشخیص داده شد",
                    "initial_failure": False,
                    "initial_failure_time": None,
                    "router_dependency": False,
                    "description": (
                        "در پنج نمونه متوالی، حداقل سه تغییر وضعیت بین حالت‌های "
                        "اتصال، ناپایداری و قطع ارتباط تشخیص داده شد."
                    ),
                    "_sort": event_start,
                })
            target_rows.sort(key=lambda row: row.get("start", 0))

        cache_window_size = 60000
        cache_window_shift = 50000
        requested_offset = (page - 1) * page_size
        window_start = (
            requested_offset // cache_window_shift
        ) * cache_window_shift

        builder_args = {
            "selected_items": selected_items,
            "baselines": baselines,
            "records_by_item": {},
            "intervals_by_item": intervals_by_item,
            "start": start,
            "end": end,
            "status_filter": status_filter,
            "status_labels": STATUS_LABELS,
            "is_router_loss_item": _is_router_loss_item,
            "last_data_clocks": streaming_processor.last_data_clocks,
        }

        window_rows, total = build_report_rows(
            **builder_args,
            offset=window_start,
            limit=cache_window_size,
            return_total=True,
        )

        total_pages = max(1, (total + page_size - 1) // page_size)
        page = min(page, total_pages)
        offset = (page - 1) * page_size

        # اگر صفحه درخواستی از انتهای گزارش عبور کرده باشد،
        # پنجره را برای آخرین صفحه معتبر دوباره می‌سازیم.
        if not total:
            window_start = 0
            window_rows = []
        elif window_start > offset:
            window_start = (
                offset // cache_window_shift
            ) * cache_window_shift
            window_rows, total = build_report_rows(
                **builder_args,
                offset=window_start,
                limit=cache_window_size,
                return_total=True,
            )

        result = {
            "mode": "status_segments",
            "range": {
                "from": start,
                "to": end,
                "from_text": format_time(start),
                "to_text": format_time(end),
            },
            "rows": window_rows,
            "window_start": window_start,
            "total": total,
            "vehicle_options": vehicle_options,
            "generated_at": format_time(now),
            "truncated": truncated,
            "data_timeout_seconds": REPORT_TIMEOUT,
        }
        self._status_report_cache.set(cache_key, result)

        cached_page = self._status_report_cache.get_page(
            cache_key,
            page,
            page_size,
        )
        if cached_page is None:
            raise RuntimeError("گزارش ساخته شد اما صفحه در پنجره Cache موجود نیست.")
        return cached_page


    def get_failure_trend_report(self, start, end):
        """اجرای گزارش روند همراه با ثبت زمان مراحل و درخواست‌های Zabbix."""
        started = time.perf_counter()
        result = None
        with collect_api_metrics() as metrics:
            try:
                result = self._build_failure_trend_report(start, end)
            except Exception as error:
                metrics.failed = True
                logger.exception(
                    "failure_trend failed: error_type=%s error=%s",
                    type(error).__name__,
                    error,
                )
                raise
            finally:
                methods = ",".join(
                    "%s:%s" % (name, count)
                    for name, count in sorted(metrics.api_methods.items())
                ) or "-"
                history_stats = metrics.history_stats
                logger.info(
                    "failure_trend total_ms=%.1f api_calls=%d "
                    "api_ms=%.1f api_methods=%s phases_ms=%s "
                    "baseline_stats=%s range_history_stats=%s "
                    "selected_items=%d history_records=%d rows=%d "
                    "truncated=%s failed=%s",
                    (time.perf_counter() - started) * 1000,
                    metrics.api_calls,
                    metrics.api_time_ms,
                    methods,
                    ",".join(
                        "%s:%.1f" % (name, elapsed)
                        for name, elapsed in sorted(metrics.phase_ms.items())
                    ) or "-",
                    ",".join(
                        "%s:%d" % (key, value)
                        for key, value in history_stats["baseline"].items()
                    ),
                    ",".join(
                        "%s:%d" % (key, value)
                        for key, value in history_stats["range_history"].items()
                    ),
                    metrics.selected_items,
                    metrics.history_records,
                    len(result.get("rows", []))
                    if isinstance(result, dict) else 0,
                    result.get("truncated", False)
                    if isinstance(result, dict) else False,
                    metrics.failed,
                )
        return result

    def _build_failure_trend_report(self, start, end):
        """ساخت گزارش روند با History محدود و Baseline مستقل هر Item."""
        start, end = int(start), int(end)
        now = int(self.clock())

        if end < start:
            raise ValueError("زمان پایان روند نمی‌تواند قبل از شروع باشد.")

        phase_started = time.perf_counter()
        fleet_hosts = self.host_repository.get_hosts_by_group()
        metrics = get_active_metrics()
        if metrics is not None:
            metrics.record_phase(
                "hosts", (time.perf_counter() - phase_started) * 1000
            )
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
        phase_started = time.perf_counter()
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

        if metrics is not None:
            metrics.record_phase(
                "items", (time.perf_counter() - phase_started) * 1000
            )
            metrics.selected_items = len(selected_items)

        if not selected_items:
            return result

        baselines, records_by_item, _, truncated = (
            self.report_repository.get_items_history_for_range(
                selected_items, start, end
            )
        )

        phase_started = time.perf_counter()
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

        if metrics is not None:
            metrics.record_phase(
                "intervals", (time.perf_counter() - phase_started) * 1000
            )
        phase_started = time.perf_counter()
        apply_router_dependency(selected_items, intervals_by_item)
        if metrics is not None:
            metrics.record_phase(
                "dependency", (time.perf_counter() - phase_started) * 1000
            )
        phase_started = time.perf_counter()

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

        if metrics is not None:
            metrics.record_phase(
                "rows", (time.perf_counter() - phase_started) * 1000
            )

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
