# -*- coding: utf-8 -*-
"""
مسئولیت: هماهنگی تولید گزارش‌های ناوگان.

وظایف:
- ارائه سرویس گزارش سلامت تجهیزات
- نگهداری مرز میان HTTP و منطق گزارش

محدودیت:
- فقط خواندن داده‌ها
- بدون عملیات تغییردهنده روی Zabbix
"""

import threading
import time
from datetime import datetime, timedelta, timezone

from application.reports.failure_trend import build_failure_trend
from application.reports.health_report import HealthReportService
from application.reports.report_cache import TTLReportCache


ROUTER_STARTUP_HISTORY_DAYS = 7
ROUTER_STARTUP_CACHE_SECONDS = 60
ROUTER_STARTUP_HISTORY_LIMIT = 1200000

TEHRAN_TZ = timezone(timedelta(hours=3, minutes=30))

UPTIME_ITEM_PRIORITIES = {
    "system.hw.uptime[hrSystemUptime.0]": 0,
    "system.net.uptime[sysUpTime.0]": 1,
}

class ReportService:
    """هماهنگ‌کننده سرویس‌های گزارش."""

    def __init__(self, host_repository, report_repository, clock=None):
        self.clock = clock or time.time
        self._startup_cache_lock = threading.RLock()
        self._startup_cache_expires = 0
        self._startup_cache_events = []
        self._failure_trend_cache = TTLReportCache(
            ttl_seconds=60,
            max_entries=1,
            max_rows=60000,
        )
        self._failure_trend_cache_lock = threading.RLock()

        self.host_repository = host_repository
        self.report_repository = report_repository

        self.health_report = HealthReportService(
            host_repository=host_repository,
            report_repository=report_repository,
            clock=self.clock,
        )

    def get_health_history(self, range_name="24h", selected_vehicle_id=None):
        """تاریخچه روزانه سلامت ناوگان با حفظ رفتار Legacy."""
        from application.reports.interval_builder import REPORT_TIMEOUT

        ranges = {"24h": 1, "7d": 7, "30d": 30}
        if range_name not in ranges:
            range_name = "24h"

        days = ranges[range_name]
        now = int(self.clock())
        today = datetime.fromtimestamp(now).date()
        first_day = today - timedelta(days=days - 1)
        start = int(datetime.combine(
            first_day, datetime.min.time()
        ).timestamp())

        hosts = self.host_repository.get_hosts_by_group()
        host_ids = [
            str(host["hostid"])
            for host in hosts
            if str(host.get("hostid", "")).isdigit()
        ]

        all_items = self.report_repository.get_report_items(host_ids)
        item_by_host = {
            str(item["hostid"]): item
            for item in all_items
            if item.get("name") == "Vehicle: Overall Health"
            and str(item.get("status", "0")) == "0"
            and str(item.get("value_type", "3")) in ("0", "3")
        }

        item_ids = [
            str(item["itemid"])
            for item in item_by_host.values()
        ]
        baseline = {}
        events = {item_id: [] for item_id in item_ids}

        # Baseline نامحدود زمانی، با جست‌وجوی گروهی و عقب‌گرد.
        baseline, baseline_truncated = (
            self.report_repository.get_latest_history_before(
                list(item_by_host.values()),
                end=start,
            )
        )

        by_type = {}
        for item in item_by_host.values():
            by_type.setdefault(
                int(item.get("value_type", 3)), []
            ).append(str(item["itemid"]))

        truncated = baseline_truncated
        for history_type, ids in by_type.items():
            records, history_truncated = (
                self.report_repository.get_history_windowed(
                    item_ids=ids,
                    history_type=history_type,
                    start=start,
                    end=now,
                )
            )
            truncated = truncated or history_truncated

            for record in records:
                item_id = str(record["itemid"])
                if item_id in events:
                    events[item_id].append((
                        int(record["clock"]),
                        str(record["value"]),
                    ))

        host_by_id = {
            str(host["hostid"]): host
            for host in hosts
        }
        vehicle_by_host = {
            str(host["hostid"]): str(host.get("host", ""))
            for host in hosts
        }

        selected_item_id = None
        selected_name = None
        if selected_vehicle_id:
            for item in item_by_host.values():
                host_id = str(item["hostid"])
                if vehicle_by_host.get(host_id) == str(selected_vehicle_id):
                    selected_item_id = str(item["itemid"])
                    selected_name = host_by_id[host_id].get("name")
                    break

        points = []
        for offset in range(days):
            day = first_day + timedelta(days=offset)
            next_day = day + timedelta(days=1)
            day_end = int(datetime.combine(
                next_day, datetime.min.time()
            ).timestamp()) - 1
            points.append(min(day_end, now))

        current_index = {item_id: 0 for item_id in item_ids}
        current_status = {}
        current_clock = {}
        for item_id in item_ids:
            if item_id in baseline:
                current_clock[item_id], current_status[item_id] = baseline[item_id]
            else:
                current_clock[item_id] = 0
                current_status[item_id] = "2"

        fleet = {"healthy": [], "problem": [], "unknown": []}
        vehicle_series = []

        status_map = {
            "0": "healthy",
            "1": "problem",
            "2": "unknown",
            "3": "disconnected",
        }

        for point in points:
            counts = {"healthy": 0, "problem": 0, "unknown": 0}

            for item_id in item_ids:
                records = events[item_id]
                index = current_index[item_id]

                while index < len(records) and records[index][0] <= point:
                    current_clock[item_id], current_status[item_id] = records[index]
                    index += 1

                current_index[item_id] = index

                if (
                    not current_clock[item_id]
                    or point - current_clock[item_id] > REPORT_TIMEOUT
                ):
                    status = "unknown"
                else:
                    status = status_map.get(
                        current_status[item_id], "unknown"
                    )

                # Legacy سه دسته شمارش داشت؛ disconnected در unknown منظور می‌شود.
                counts[status if status in counts else "unknown"] += 1

                if item_id == selected_item_id:
                    vehicle_series.append({
                        "time": point,
                        "status": status,
                    })

            for key in fleet:
                fleet[key].append(counts[key])

        return {
            "range": range_name,
            "generated_at": now,
            "labels": points,
            "fleet": fleet,
            "vehicle": {
                "id": selected_vehicle_id,
                "name": selected_name,
                "points": vehicle_series,
            },
            "truncated": truncated,
            "vehicle_count": len(hosts),
        }

    def get_status_segment_report(self, params=None):
        """گزارش بازه‌ای وضعیت تجهیزات را تولید می‌کند."""
        return self.health_report.get_status_segment_report(params)

    def get_failure_trend(self):
        """روند هفت‌روزه خرابی‌ها را با کش کوتاه‌مدت تولید می‌کند."""
        now = int(self.clock())
        today = datetime.fromtimestamp(now).date()
        start = datetime.combine(
            today - timedelta(days=6),
            datetime.min.time(),
        )
        start_ts = int(start.timestamp())
        cache_key = "failure-trend:{}:{}".format(start_ts, now // 60)

        with self._failure_trend_cache_lock:
            cached = self._failure_trend_cache.get(cache_key)
            if cached is not None:
                return cached

            report = self.health_report.get_failure_trend_report(
                start_ts, now
            )
            result = build_failure_trend(report, now)
            self._failure_trend_cache.set(cache_key, result)
            return result

    @staticmethod
    def _parse_startup_report_time(value):
        """تبدیل timestamp یا ISO datetime با حفظ رفتار Legacy."""
        if not value:
            return None

        try:
            if str(value).isdigit():
                return int(value)

            parsed = datetime.fromisoformat(str(value))

            if parsed.tzinfo is None:
                parsed = parsed.replace(tzinfo=TEHRAN_TZ)

            return int(parsed.timestamp())

        except (TypeError, ValueError, OverflowError):
            raise ValueError(
                "Invalid report date/time: {}".format(value)
            )

    def _get_router_startup_events(self, hosts, now):
        """تشخیص Boot از روی نمونه‌های متوالی Uptime با Cache شصت‌ثانیه‌ای."""
        with self._startup_cache_lock:
            if self._startup_cache_expires > now:
                return list(self._startup_cache_events)

            host_by_id = {
                str(host["hostid"]): host
                for host in hosts
            }

            if not host_by_id:
                self._startup_cache_events = []
                self._startup_cache_expires = (
                    now + ROUTER_STARTUP_CACHE_SECONDS
                )
                return []

            items = self.report_repository.get_report_items(
                list(host_by_id.keys())
            )

            selected = {}

            for item in items:
                key = item.get("key_")
                priority = UPTIME_ITEM_PRIORITIES.get(key)

                if priority is None:
                    continue

                host_id = str(item.get("hostid"))
                if host_id not in host_by_id:
                    continue

                current = selected.get(host_id)
                if current is None or priority < current[0]:
                    selected[host_id] = (priority, item)

            selected_items = [
                value[1] for value in selected.values()
            ]

            if not selected_items:
                self._startup_cache_events = []
                self._startup_cache_expires = (
                    now + ROUTER_STARTUP_CACHE_SECONDS
                )
                return []

            item_ids = [
                str(item["itemid"])
                for item in selected_items
            ]

            item_to_host = {
                str(item["itemid"]): str(item["hostid"])
                for item in selected_items
            }

            history = self.report_repository.get_history(
                item_ids=item_ids,
                history_type=3,
                start=now - ROUTER_STARTUP_HISTORY_DAYS * 86400,
                end=now,
                sort_order="ASC",
                limit=ROUTER_STARTUP_HISTORY_LIMIT,
            )

            samples_by_item = {}

            for record in history:
                item_id = str(record.get("itemid"))

                try:
                    clock = int(record["clock"])
                    uptime = int(float(record["value"]))
                except (
                    KeyError,
                    TypeError,
                    ValueError,
                    OverflowError,
                ):
                    continue

                if uptime < 0 or clock <= 0:
                    continue

                samples_by_item.setdefault(item_id, []).append(
                    (clock, uptime)
                )

            events = []
            seen = set()

            for item_id, host_id in item_to_host.items():
                samples = samples_by_item.get(item_id, [])
                samples.sort(key=lambda sample: sample[0])

                previous = None

                for clock, uptime in samples:
                    if previous is not None:
                        previous_clock, previous_uptime = previous

                        elapsed = max(0, clock - previous_clock)
                        expected_uptime = previous_uptime + elapsed
                        tolerance = max(15, int(elapsed * 0.05))

                        if uptime + tolerance < expected_uptime:
                            boot_timestamp = clock - uptime

                            if (
                                boot_timestamp >= previous_clock - 5
                                and boot_timestamp <= now
                            ):
                                host = host_by_id.get(host_id)

                                if host:
                                    event_key = (
                                        host_id,
                                        boot_timestamp,
                                    )

                                    if event_key not in seen:
                                        seen.add(event_key)
                                        events.append({
                                            "vehicle_id": str(host["host"]),
                                            "vehicle_name": host["name"],
                                            "startup_timestamp": boot_timestamp,
                                        })

                    previous = (clock, uptime)

            events.sort(
                key=lambda row: row["startup_timestamp"],
                reverse=True,
            )

            self._startup_cache_events = events
            self._startup_cache_expires = (
                now + ROUTER_STARTUP_CACHE_SECONDS
            )

            return list(events)

    def get_startup_report(self, params=None):
        """گزارش راه‌اندازی روترها در محدوده تاریخچه هفت‌روزه."""
        params = params or {}

        now = int(self.clock())
        retention_start = (
            now - ROUTER_STARTUP_HISTORY_DAYS * 86400
        )

        vehicle_id = str(params.get("vehicle_id", "") or "")
        from_value = params.get("from", "") or ""
        to_value = params.get("to", "") or ""

        if vehicle_id and not vehicle_id.isdigit():
            raise ValueError("شناسه خودرو معتبر نیست.")

        from_clock = (
            self._parse_startup_report_time(from_value)
            if from_value else retention_start
        )
        to_clock = (
            self._parse_startup_report_time(to_value)
            if to_value else now
        )

        if from_clock is None:
            from_clock = retention_start

        if to_clock is None:
            to_clock = now

        if from_clock < retention_start:
            raise ValueError(
                "تاریخچه Uptime فقط برای ۷ روز اخیر نگهداری می‌شود. "
                "لطفاً بازه‌ای در محدوده ۷ روز اخیر انتخاب کنید."
            )

        if from_clock > to_clock:
            raise ValueError("زمان شروع نباید بعد از زمان پایان باشد.")

        if from_clock > now:
            raise ValueError("زمان شروع نمی‌تواند در آینده باشد.")

        to_clock = min(to_clock, now)

        hosts = self.host_repository.get_hosts_by_group()

        vehicle_options = [
            {
                "value": str(host["host"]),
                "label": host["name"],
            }
            for host in hosts
        ]

        events = self._get_router_startup_events(hosts, now)

        rows = [
            row for row in events
            if from_clock <= row["startup_timestamp"] <= to_clock
            and (
                not vehicle_id
                or str(row["vehicle_id"]) == vehicle_id
            )
        ]

        rows.sort(
            key=lambda row: row["startup_timestamp"],
            reverse=True,
        )

        return {
            "rows": rows,
            "vehicle_options": vehicle_options,
            "generated_at": now,
            "history_days": ROUTER_STARTUP_HISTORY_DAYS,
            "oldest_available": retention_start,
        }
