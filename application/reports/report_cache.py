# -*- coding: utf-8 -*-
"""کش محدود و زمان‌دار گزارش‌ها با کنترل حافظه و محاسبات هم‌زمان."""

import time
from collections import OrderedDict
from copy import deepcopy
from threading import RLock


class TTLReportCache:
    def __init__(
        self,
        ttl_seconds=15,
        max_entries=8,
        max_rows=20000,
        clock=None,
    ):
        self.ttl_seconds = max(1, int(ttl_seconds))
        self.max_entries = max(1, int(max_entries))
        self.max_rows = max(1, int(max_rows))
        self.clock = clock or time.monotonic
        self._entries = OrderedDict()
        self._lock = RLock()

    def _remove_locked(self, key):
        self._entries.pop(key, None)

    def get(self, key):
        now = self.clock()
        with self._lock:
            entry = self._entries.get(key)
            if entry is None:
                return None

            expires_at, value, row_count = entry
            if expires_at <= now:
                self._remove_locked(key)
                return None

            self._entries.move_to_end(key)
            return deepcopy(value)

    def get_page(self, key, page, page_size):
        page = max(1, int(page))
        page_size = max(1, int(page_size))
        now = self.clock()
        with self._lock:
            entry = self._entries.get(key)
            if entry is None:
                return None

            expires_at, value, row_count = entry
            if expires_at <= now:
                self._remove_locked(key)
                return None

            self._entries.move_to_end(key)
            rows = value.get("rows", [])
            pagination = value.get("pagination") or {}
            total = int(
                value.get("total", pagination.get("total", len(rows)))
            )
            window_start = int(value.get("window_start", 0))
            total_pages = max(1, (total + page_size - 1) // page_size)
            page = min(page, total_pages)
            offset = (page - 1) * page_size
            page_end = min(offset + page_size, total)
            window_end = window_start + len(rows)

            # فقط وقتی کل صفحه در پنجره ذخیره‌شده موجود باشد پاسخ بده.
            if offset < window_start or page_end > window_end:
                return None

            result = {
                name: deepcopy(item)
                for name, item in value.items()
                if name not in ("rows", "pagination", "total", "window_start")
            }
            local_offset = offset - window_start
            result["rows"] = deepcopy(
                rows[local_offset:local_offset + page_size]
            )
            result["pagination"] = {
                "page": page,
                "page_size": page_size,
                "total": total,
                "total_pages": total_pages,
            }
            return result

    def set(self, key, value):
        rows = value.get("rows", []) if isinstance(value, dict) else []
        row_count = len(rows)

        if row_count > self.max_rows:
            return

        stored_value = deepcopy(value)
        with self._lock:
            self._remove_locked(key)
            self._entries[key] = (
                self.clock() + self.ttl_seconds,
                stored_value,
                row_count,
            )
            self._entries.move_to_end(key)

            while len(self._entries) > self.max_entries:
                oldest_key = next(iter(self._entries))
                self._remove_locked(oldest_key)

    def clear(self):
        with self._lock:
            self._entries.clear()
    