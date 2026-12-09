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


class ReportRepository:
    DATA_LIMIT = 2000000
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
        تاریخچه را در پنجره‌های زمانی می‌خواند.

        اگر یک پنجره به سقف داده برسد، پنجره به بازه‌های کوچک‌تر
        تقسیم می‌شود. در صورت رسیدن به یک ثانیه و باقی‌ماندن
        بیش از سقف، truncated=True گزارش می‌شود.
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
        pending = []
        cursor = start

        while cursor <= end:
            window_end = min(end, cursor + window_seconds - 1)
            pending.append((cursor, window_end))
            cursor = window_end + 1

        while pending:
            window_start, window_end = pending.pop(0)

            result = self.get_history(
                item_ids=item_ids,
                history_type=history_type,
                start=window_start,
                end=window_end,
                sort_order="ASC",
                limit=limit,
            )

            if len(result) >= limit:
                if window_start < window_end:
                    midpoint = (window_start + window_end) // 2

                    pending.insert(
                        0, (midpoint + 1, window_end)
                    )
                    pending.insert(
                        0, (window_start, midpoint)
                    )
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

    def get_items_history_for_range(self, items, start, end):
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

        # Baseline مستقل برای هر Item؛ limit=1 گروهی معتبر نیست.
        if start > 0:
            for history_type, item_ids in ids_by_type.items():
                for item_id in item_ids:
                    previous = self.get_history(
                        item_ids=[item_id],
                        history_type=history_type,
                        start=0,
                        end=start - 1,
                        sort_order="DESC",
                        limit=1,
                    )
                    if previous:
                        record = max(
                            previous,
                            key=lambda row: int(row["clock"]),
                        )
                        baseline_by_item[item_id] = (
                            int(record["clock"]),
                            str(record["value"]),
                        )

        # تاریخچه اصلی فقط در بازه درخواستی خوانده می‌شود.
        for history_type, item_ids in ids_by_type.items():
            records, was_truncated = self.get_history_windowed(
                item_ids=item_ids,
                history_type=history_type,
                start=start,
                end=end,
            )
            truncated = truncated or was_truncated

            for record in records:
                item_id = str(record["itemid"])
                if item_id in records_by_item:
                    records_by_item[item_id].append((
                        int(record["clock"]),
                        str(record["value"]),
                    ))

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

