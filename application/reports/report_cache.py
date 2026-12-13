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
        self._row_count = 0
        self._lock = RLock()

    def _remove_locked(self, key):
        entry = self._entries.pop(key, None)
        if entry is not None:
            self._row_count -= entry[2]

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
            total = len(rows)
            total_pages = max(1, (total + page_size - 1) // page_size)
            page = min(page, total_pages)
            offset = (page - 1) * page_size

            result = {
                name: deepcopy(item)
                for name, item in value.items()
                if name != "rows" and name != "pagination"
            }
            result["rows"] = deepcopy(rows[offset:offset + page_size])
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
            self._row_count += row_count
            self._entries.move_to_end(key)

            while (
                len(self._entries) > self.max_entries
                or self._row_count > self.max_rows
            ):
                oldest_key = next(iter(self._entries))
                self._remove_locked(oldest_key)

    def clear(self):
        with self._lock:
            self._entries.clear()
            self._row_count = 0
