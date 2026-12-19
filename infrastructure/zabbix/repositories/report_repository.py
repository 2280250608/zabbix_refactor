# -*- coding: utf-8 -*-
"""
مسئولیت: دریافت داده خام موردنیاز گزارش‌های ناوگان از Zabbix.

وظایف:
- دریافت گروهی Itemهای فعال Hostهای خودرو
- دریافت History عددی با تفکیک value_type
- دریافت آخرین نمونه پیش از شروع بازه به‌عنوان Baseline
- دریافت تاریخچه در پنجره‌های زمانی و کنترل سقف داده
- حذف رکوردهای کاملاً تکراری بدون حذف نمونه‌های معتبر

وابستگی‌ها:
- ZabbixClient
- ZabbixResponseError

محدودیت:
- هیچ محاسبه وضعیت، بازه خرابی یا منطق تجاری انجام نمی‌دهد.
- هیچ عملیات تغییردهنده‌ای روی Zabbix اجرا نمی‌کند.
"""

from infrastructure.zabbix.client import ZabbixClient
from infrastructure.zabbix.exceptions import ZabbixResponseError
from time import perf_counter
from infrastructure.zabbix.request_metrics import get_active_metrics


class ReportRepository:
    DATA_LIMIT = 100000
    HISTORY_ITEM_BATCH_SIZE = 25
    BASELINE_SECONDS = 86400
    WINDOW_SECONDS = 86400
    FIRST_HISTORY_LIMIT = 100000

    ITEM_FIELDS = [
        "itemid",
        "hostid",
        "name",
        "key_",
        "value_type",
        "status",
        "state",
        "lastclock",
    ]

    HISTORY_FIELDS = ["itemid", "clock", "value"]

    def __init__(self, client=None, config=None):
        self.client = client or ZabbixClient(config=config)

    def _api(self, method, params):
        result = self.client.api_call(method, params)

        if not isinstance(result, list):
            raise ZabbixResponseError(
                "%s returned an invalid list response." % method
            )

        return result

    @staticmethod
    def _normalize_ids(values, field_name):
        if values is None:
            return []

        if not isinstance(values, (list, tuple, set)):
            values = [values]

        result = []
        for value in values:
            value = str(value).strip()

            if not value or not value.isdigit():
                raise ValueError(
                    "%s must contain numeric IDs only." % field_name
                )

            if value not in result:
                result.append(value)

        return result

    @staticmethod
    def _validate_timestamp(value, field_name):
        if isinstance(value, bool):
            raise ValueError("%s must be an integer timestamp." % field_name)

        try:
            result = int(value)
        except (TypeError, ValueError):
            raise ValueError(
                "%s must be an integer timestamp." % field_name
            )

        if result < 0:
            raise ValueError("%s cannot be negative." % field_name)

        return result

    def get_report_items(self, host_ids):
        """تمام Itemهای فعال Hostهای مشخص‌شده را به‌صورت گروهی می‌خواند."""
        host_ids = self._normalize_ids(host_ids, "host_ids")

        if not host_ids:
            return []

        result = self._api("item.get", {
            "output": self.ITEM_FIELDS,
            "hostids": host_ids,
            "filter": {"status": 0},
        })

        return result

    def get_history(
        self,
        item_ids,
        history_type,
        start,
        end,
        sort_order="ASC",
        limit=None,
    ):
        """History گروهی را برای یک نوع داده و بازه زمانی می‌خواند."""
        item_ids = self._normalize_ids(item_ids, "item_ids")

        if not item_ids:
            return []

        if isinstance(history_type, bool) or int(history_type) not in (0, 3):
            raise ValueError("Only numeric history types 0 and 3 are supported.")

        start = self._validate_timestamp(start, "start")
        end = self._validate_timestamp(end, "end")

        if end < start:
            raise ValueError("History end cannot be before start.")

        if sort_order not in ("ASC", "DESC"):
            raise ValueError("sort_order must be ASC or DESC.")

        params = {
            "output": self.HISTORY_FIELDS,
            "history": int(history_type),
            "itemids": item_ids,
            "time_from": start,
            "time_till": end,
            "sortfield": "clock",
            "sortorder": sort_order,
        }

        if limit is not None:
            if isinstance(limit, bool) or not isinstance(limit, int) or limit < 1:
                raise ValueError("limit must be a positive integer.")
            params["limit"] = limit

        return self._api("history.get", params)

    def iter_history_chunks(
        self,
        item_ids,
        history_type,
        start,
        end,
        window_seconds=None,
        limit=None,
    ):
        """
        تاریخچه را به‌صورت قطعه‌های زمانی مرتب‌شده تحویل می‌دهد.

        هر قطعه پس از دریافت کامل تمام دسته‌های Item همان بازه
        تحویل می‌شود. در صورت اشباع، کل بازه تقسیم و دوباره خوانده
        می‌شود تا ترتیب زمانی سراسری حفظ شود.

        خروجی هر قطعه:
            {
                "start": int,
                "end": int,
                "records": [
                    {"itemid": str, "clock": int, "value": str}
                ],
                "truncated": bool,
            }

        فقط داده‌های پنجره در حال پردازش در حافظه نگهداری می‌شوند.
        """
        item_ids = self._normalize_ids(item_ids, "item_ids")

        if isinstance(history_type, bool) or int(history_type) not in (0, 3):
            raise ValueError(
                "Only numeric history types 0 and 3 are supported."
            )
        history_type = int(history_type)

        start = self._validate_timestamp(start, "start")
        end = self._validate_timestamp(end, "end")

        if end < start:
            raise ValueError("History end cannot be before start.")

        if window_seconds is None:
            window_seconds = self.WINDOW_SECONDS

        if (
            isinstance(window_seconds, bool)
            or not isinstance(window_seconds, int)
            or window_seconds < 1
        ):
            raise ValueError("window_seconds must be a positive integer.")

        if limit is None:
            limit = self.DATA_LIMIT

        if isinstance(limit, bool) or not isinstance(limit, int) or limit < 1:
            raise ValueError("limit must be a positive integer.")

        batch_size = self.HISTORY_ITEM_BATCH_SIZE
        if (
            isinstance(batch_size, bool)
            or not isinstance(batch_size, int)
            or batch_size < 1
        ):
            raise ValueError("HISTORY_ITEM_BATCH_SIZE must be positive.")

        if not item_ids:
            return

        batches = [
            item_ids[offset:offset + batch_size]
            for offset in range(0, len(item_ids), batch_size)
        ]

        pending = []
        cursor = start

        while cursor <= end:
            window_end = min(end, cursor + window_seconds - 1)
            pending.append((cursor, window_end))
            cursor = window_end + 1

        while pending:
            window_start, window_end = pending.pop(0)
            metrics = get_active_metrics()
            if metrics is not None:
                metrics.record_history_window()
            window_records = []
            saturated = False

            # تمام دسته‌ها باید برای همین پنجره بررسی شوند.
            for batch_ids in batches:
                result = self.get_history(
                    item_ids=batch_ids,
                    history_type=history_type,
                    start=window_start,
                    end=window_end,
                    sort_order="ASC",
                    limit=limit,
                )

                if len(result) >= limit:
                    saturated = True

                for record in result:
                    item_id = str(record.get("itemid", "")).strip()
                    if item_id not in batch_ids:
                        continue

                    window_records.append({
                        "itemid": item_id,
                        "clock": int(record["clock"]),
                        "value": str(record["value"]),
                    })

            # در صورت اشباع، نتایج تلاش فعلی تحویل داده نمی‌شوند.
            if saturated and window_start < window_end:
                if metrics is not None:
                    metrics.record_history_window(split=True)
                midpoint = (window_start + window_end) // 2

                # درج در ابتدای صف، با حفظ ترتیب زمانی.
                pending.insert(0, (midpoint + 1, window_end))
                pending.insert(0, (window_start, midpoint))
                continue

            # حذف تکرار دقیق فقط در محدوده همین قطعه.
            unique_records = {}
            for record in window_records:
                key = (
                    record["itemid"],
                    record["clock"],
                    record["value"],
                )
                unique_records[key] = record

            records = sorted(
                unique_records.values(),
                key=lambda row: (
                    row["clock"],
                    row["itemid"],
                    row["value"],
                ),
            )

            yield {
                "start": window_start,
                "end": window_end,
                "records": records,
                "truncated": saturated,
            }

    def get_history_windowed(
        self,
        item_ids,
        history_type,
        start,
        end,
        window_seconds=None,
        limit=None,
    ):
        """
        تاریخچه را با دسته‌بندی Itemها و پنجره‌های زمانی دریافت می‌کند.

        هر درخواست حداکثر HISTORY_ITEM_BATCH_SIZE شناسه دارد.
        اگر پنجره‌ای به سقف داده برسد، همان پنجره نصف می‌شود.
        رکوردهای تکراری دقیق حذف و خروجی نهایی مرتب می‌شود.
        """
        item_ids = self._normalize_ids(item_ids, "item_ids")

        start = self._validate_timestamp(start, "start")
        end = self._validate_timestamp(end, "end")

        if end < start:
            raise ValueError("History end cannot be before start.")

        if not item_ids:
            return [], False

        if window_seconds is None:
            window_seconds = self.WINDOW_SECONDS

        if (
            isinstance(window_seconds, bool)
            or not isinstance(window_seconds, int)
            or window_seconds < 1
        ):
            raise ValueError("window_seconds must be a positive integer.")

        if limit is None:
            limit = self.DATA_LIMIT

        if isinstance(limit, bool) or not isinstance(limit, int) or limit < 1:
            raise ValueError("limit must be a positive integer.")

        records = []
        seen = set()
        truncated = False
        batch_size = self.HISTORY_ITEM_BATCH_SIZE

        if (
            isinstance(batch_size, bool)
            or not isinstance(batch_size, int)
            or batch_size < 1
        ):
            raise ValueError("HISTORY_ITEM_BATCH_SIZE must be positive.")

        for batch_offset in range(0, len(item_ids), batch_size):
            batch_ids = item_ids[batch_offset:batch_offset + batch_size]
            pending = []
            cursor = start

            while cursor <= end:
                window_end = min(end, cursor + window_seconds - 1)
                pending.append((cursor, window_end))
                cursor = window_end + 1

            while pending:
                window_start, window_end = pending.pop(0)
                metrics = get_active_metrics()
                if metrics is not None:
                    metrics.record_history_window()

                result = self.get_history(
                    item_ids=batch_ids,
                    history_type=history_type,
                    start=window_start,
                    end=window_end,
                    sort_order="ASC",
                    limit=limit,
                )

                if len(result) >= limit:
                    if window_start < window_end:
                        if metrics is not None:
                            metrics.record_history_window(split=True)
                        midpoint = (window_start + window_end) // 2
                        pending.insert(0, (midpoint + 1, window_end))
                        pending.insert(0, (window_start, midpoint))
                        continue

                    truncated = True

                for record in result:
                    item_id = str(record.get("itemid", ""))
                    clock = int(record["clock"])
                    value = str(record["value"])
                    unique_key = (item_id, clock, value)

                    if unique_key in seen:
                        continue

                    seen.add(unique_key)
                    records.append({
                        "itemid": item_id,
                        "clock": clock,
                        "value": value,
                    })

        records.sort(
            key=lambda row: (row["clock"], row["itemid"], row["value"])
        )

        return records, truncated


    def get_recent_baselines(self, items, start, window_seconds=180):
        """
        آخرین نمونه معتبر هر Item را فقط از پنجره محدود قبل از شروع
        گزارش دریافت می‌کند.

        خروجی:
            (baseline_by_item, truncated)
        """
        start = self._validate_timestamp(start, "start")

        if (
            isinstance(window_seconds, bool)
            or not isinstance(window_seconds, int)
            or window_seconds < 1
        ):
            raise ValueError("window_seconds must be a positive integer.")

        baseline_by_item = {}
        ids_by_type = {}

        if start <= 0:
            return baseline_by_item, False

        history_start = max(0, start - window_seconds)
        history_end = start - 1

        for item in items:
            item_id = str(item.get("itemid", "")).strip()
            if not item_id or not item_id.isdigit():
                raise ValueError("Item contains an invalid itemid.")

            lastclock = item.get("lastclock")
            if lastclock is not None:
                try:
                    if int(lastclock or 0) <= 0:
                        continue
                except (TypeError, ValueError):
                    continue

            try:
                history_type = int(item.get("value_type", 3))
            except (TypeError, ValueError):
                continue

            if history_type not in (0, 3):
                continue

            ids_by_type.setdefault(history_type, []).append(item_id)

        truncated = False

        for history_type, item_ids in ids_by_type.items():
            item_ids = list(dict.fromkeys(item_ids))

            chunks = self.iter_history_chunks(
                item_ids=item_ids,
                history_type=history_type,
                start=history_start,
                end=history_end,
                window_seconds=window_seconds,
            )

            for chunk in chunks:
                truncated = truncated or chunk["truncated"]

                for record in chunk["records"]:
                    item_id = record["itemid"]
                    clock = record["clock"]
                    current = baseline_by_item.get(item_id)

                    # در زمان برابر، اولین رکورد مرتب‌شده حفظ می‌شود.
                    if current is None or clock > current[0]:
                        baseline_by_item[item_id] = (
                            clock,
                            record["value"],
                        )

        return baseline_by_item, truncated


    def get_items_history(self, items, start, end):
        """
        تاریخچه بازه به‌همراه Baseline یک‌روزه را برای Itemها می‌خواند.

        خروجی:
        baseline_by_item:
            آخرین نمونه هر Item پیش از شروع بازه

        records_by_item:
            نمونه‌های بازه، مرتب‌شده بر اساس زمان

        item_by_id:
            Itemهای عددی معتبر

        truncated:
            مشخص می‌کند دریافت داده به سقف مجاز رسیده است.
        """
        start = self._validate_timestamp(start, "start")
        end = self._validate_timestamp(end, "end")

        if end < start:
            raise ValueError("History end cannot be before start.")

        ids_by_type = {}
        item_by_id = {}

        for item in items:
            item_id = str(item.get("itemid", "")).strip()

            if not item_id or not item_id.isdigit():
                raise ValueError("Item contains an invalid itemid.")

            history_type = int(item.get("value_type", 3))

            if history_type not in (0, 3):
                continue

            item_by_id[item_id] = item
            ids_by_type.setdefault(history_type, []).append(item_id)

        records_by_item = {
            item_id: [] for item_id in item_by_id
        }
        baseline_by_item = {}
        truncated = False

        baseline_start = max(0, start - self.BASELINE_SECONDS)

        for history_type, item_ids in ids_by_type.items():
            item_ids = list(dict.fromkeys(item_ids))

            before = self.get_history(
                item_ids=item_ids,
                history_type=history_type,
                start=baseline_start,
                end=max(baseline_start, start - 1),
                sort_order="DESC",
                limit=self.DATA_LIMIT,
            )

            if len(before) >= self.DATA_LIMIT:
                truncated = True

            for record in before:
                item_id = str(record["itemid"])
                clock = int(record["clock"])
                old = baseline_by_item.get(item_id)

                if old is None or clock > old[0]:
                    baseline_by_item[item_id] = (
                        clock,
                        str(record["value"]),
                    )

            current = self.get_history(
                item_ids=item_ids,
                history_type=history_type,
                start=start,
                end=end,
                sort_order="ASC",
                limit=self.DATA_LIMIT,
            )

            if len(current) >= self.DATA_LIMIT:
                truncated = True

            # رفتار سازگار با Legacy: یک درخواست برای کل بازه؛
            # در صورت رسیدن به سقف، فقط وضعیت truncated فعال می‌شود.
            seen_records = set()

            for record in current:
                item_id = str(record["itemid"])

                if item_id not in records_by_item:
                    continue

                sample = (
                    int(record["clock"]),
                    str(record["value"]),
                )
                unique_key = (item_id, sample[0], sample[1])

                if unique_key in seen_records:
                    continue

                seen_records.add(unique_key)
                records_by_item[item_id].append(sample)

        for item_id in records_by_item:
            records_by_item[item_id].sort(key=lambda row: row[0])

        return (
            baseline_by_item,
            records_by_item,
            item_by_id,
            truncated,
        )

    def get_latest_history_before(self, items, end, initial_window=86400):
        """
        آخرین رکورد مستقل هر Item پیش از end را با جست‌وجوی گروهی می‌یابد.
        بازه جست‌وجو به‌صورت نمایی گسترش می‌یابد و Itemهای پیدا‌شده
        از درخواست‌های بعدی حذف می‌شوند.
        """
        end = self._validate_timestamp(end, "end")

        if (
            isinstance(initial_window, bool)
            or not isinstance(initial_window, int)
            or initial_window < 1
        ):
            raise ValueError("initial_window must be a positive integer.")

        ids_by_type = {}
        for item in items:
            item_id = str(item.get("itemid", "")).strip()
            if not item_id or not item_id.isdigit():
                continue

            try:
                history_type = int(item.get("value_type", 3))
            except (TypeError, ValueError):
                continue

            if history_type not in (0, 3):
                continue

            if "lastclock" in item and int(item.get("lastclock") or 0) <= 0:
                continue

            ids_by_type.setdefault(history_type, []).append(item_id)

        result = {}
        truncated = False
        for history_type, item_ids in ids_by_type.items():
            unresolved = list(dict.fromkeys(item_ids))
            window = initial_window
            cursor = end - 1

            while unresolved and cursor >= 0:
                window_start = max(0, cursor - window + 1)

                records, window_truncated = self.get_history_windowed(
                    item_ids=unresolved,
                    history_type=history_type,
                    start=window_start,
                    end=cursor,
                    window_seconds=window,
                )
                truncated = truncated or window_truncated

                latest = {}
                for record in records:
                    item_id = str(record["itemid"])
                    sample = (
                        int(record["clock"]),
                        str(record["value"]),
                    )
                    current = latest.get(item_id)
                    if current is None or sample[0] > current[0]:
                        latest[item_id] = sample

                for item_id, sample in latest.items():
                    result[item_id] = sample

                unresolved = [
                    item_id for item_id in unresolved
                    if item_id not in latest
                ]

                if window_start == 0:
                    break

                cursor = window_start - 1
                window *= 2

        return result, truncated

    def get_items_history_for_range(self, items, start, end, baseline_window=None):
        """
        دریافت تاریخچه محدود به بازه، همراه با آخرین Baseline مستقل هر Item.

        Baseline برای هر Item جداگانه خوانده می‌شود؛ زیرا limit=1
        در history.get گروهی، آخرین رکورد هر Item را تضمین نمی‌کند.
        """
        start = self._validate_timestamp(start, "start")
        end = self._validate_timestamp(end, "end")

        if end < start:
            raise ValueError("History end cannot be before start.")

        item_by_id = {}
        ids_by_type = {}

        for item in items:
            item_id = str(item.get("itemid", "")).strip()
            if not item_id:
                continue

            history_type = int(item.get("value_type"))
            if history_type not in (0, 3):
                continue

            item_by_id[item_id] = item
            ids_by_type.setdefault(history_type, []).append(item_id)

        records_by_item = {
            item_id: [] for item_id in item_by_id
        }
        baseline_by_item = {}
        truncated = False

        metrics = get_active_metrics()
        phase_started = perf_counter()
        if metrics is not None:
            metrics.history_phase = "baseline"
        # Baseline نامحدود با جست‌وجوی گروهی و تدریجی دریافت می‌شود.
        if start > 0 and baseline_window is None:
            baseline_by_item, baseline_truncated = (
                self.get_latest_history_before(
                    list(item_by_id.values()),
                    end=start,
                )
            )
            truncated = truncated or baseline_truncated
        if metrics is not None:
            metrics.record_phase("baseline", (perf_counter() - phase_started) * 1000)

        # در حالت Baseline محدود، Baseline و بازه اصلی در یک خواندن
        # پیوسته دریافت می‌شوند؛ سپس در حافظه از هم تفکیک می‌شوند.
        if metrics is not None:
            metrics.history_phase = "range_history"
        phase_started = perf_counter()
        for history_type, item_ids in ids_by_type.items():
            history_start = start
            if start > 0 and baseline_window is not None:
                history_start = max(0, start - int(baseline_window))

            records, was_truncated = self.get_history_windowed(
                item_ids=item_ids,
                history_type=history_type,
                start=history_start,
                end=end,
            )
            truncated = truncated or was_truncated

            for record in records:
                item_id = str(record["itemid"])
                if item_id not in records_by_item:
                    continue

                clock = int(record["clock"])
                value = str(record["value"])

                if clock < start:
                    item = item_by_id[item_id]
                    has_valid_lastclock = (
                        "lastclock" not in item
                        or int(item.get("lastclock") or 0) > 0
                    )
                    if has_valid_lastclock:
                        current = baseline_by_item.get(item_id)
                        if current is None or clock > current[0]:
                            baseline_by_item[item_id] = (clock, value)
                    continue

                records_by_item[item_id].append((clock, value))

        if metrics is not None:
            metrics.history_records = sum(
                len(records) for records in records_by_item.values()
            )
            metrics.history_phase = None
            metrics.record_phase("range_history", (perf_counter() - phase_started) * 1000)

        for item_id in records_by_item:
            records_by_item[item_id].sort(
                key=lambda row: (row[0], row[1])
            )

        return (
            baseline_by_item,
            records_by_item,
            item_by_id,
            truncated,
        )

    def get_items_history_from_first(self, items, end):
        """
        تاریخچه Itemها را از اولین رکورد موجود تا انتهای گزارش می‌خواند.

        برای هر نوع داده، ابتدا اولین رکورد با limit=1 پیدا می‌شود.
        سپس تاریخچه از زمان آن رکورد با تقسیم بازه‌های اشباع‌شده دریافت
        می‌شود. این رفتار برای گزارش status_segments است.
        """
        end = self._validate_timestamp(end, "end")

        ids_by_type = {}
        item_by_id = {}

        for item in items:
            item_id = str(item.get("itemid", "")).strip()

            if not item_id or not item_id.isdigit():
                raise ValueError("Item contains an invalid itemid.")

            history_type = int(item.get("value_type", 3))

            if history_type not in (0, 3):
                continue

            item_by_id[item_id] = item
            ids_by_type.setdefault(history_type, []).append(item_id)

        records_by_item = {
            item_id: [] for item_id in item_by_id
        }
        truncated = False

        for history_type, item_ids in ids_by_type.items():
            item_ids = list(dict.fromkeys(item_ids))

            # مطابق Legacy، limit=1 برای کل گروه Itemها اعمال می‌شود.
            first_records = self._api("history.get", {
                "output": self.HISTORY_FIELDS,
                "history": history_type,
                "itemids": item_ids,
                "sortfield": "clock",
                "sortorder": "ASC",
                "limit": 1,
            })

            if not first_records:
                continue

            first_clock = min(
                int(record["clock"]) for record in first_records
            )

            if first_clock > end:
                continue

            records, was_truncated = self.get_history_windowed(
                item_ids=item_ids,
                history_type=history_type,
                start=first_clock,
                end=end,
                window_seconds=end - first_clock + 1,
                limit=self.FIRST_HISTORY_LIMIT,
            )

            truncated = truncated or was_truncated

            for record in records:
                item_id = str(record["itemid"])

                if item_id not in records_by_item:
                    continue

                records_by_item[item_id].append((
                    int(record["clock"]),
                    str(record["value"]),
                ))

        for item_id in records_by_item:
            records_by_item[item_id] = sorted(
                set(records_by_item[item_id]),
                key=lambda sample: (sample[0], sample[1]),
            )

        return records_by_item, item_by_id, truncated

