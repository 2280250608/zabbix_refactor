# -*- coding: utf-8 -*-
"""اندازه‌گیری درخواست‌های Zabbix در محدوده اجرای هر گزارش."""

from contextvars import ContextVar
from functools import wraps
from time import perf_counter


_ACTIVE_METRICS = ContextVar("zabbix_request_metrics", default=None)


class ZabbixRequestMetrics:
    def __init__(self):
        self.api_calls = 0
        self.api_time_ms = 0.0
        self.api_methods = {}
        self.cache_hit = False
        self.history_records = 0
        self.selected_items = 0
        self.failed = False
        self.phase_ms = {}
        self.history_phase = None
        self.history_stats = {
            "baseline": {"calls": 0, "records": 0, "windows": 0, "splits": 0},
            "range_history": {"calls": 0, "records": 0, "windows": 0, "splits": 0},
        }

    def record_phase(self, name, elapsed_ms):
        self.phase_ms[name] = self.phase_ms.get(name, 0.0) + elapsed_ms

    def record_history_response(self, record_count):
        stats = self.history_stats.get(self.history_phase)
        if stats is not None:
            stats["calls"] += 1
            stats["records"] += record_count

    def record_history_window(self, split=False):
        stats = self.history_stats.get(self.history_phase)
        if stats is not None:
            stats["windows"] += 1
            if split:
                stats["splits"] += 1

    def record_api_call(self, method, elapsed_ms):
        self.api_calls += 1
        self.api_time_ms += elapsed_ms
        self.api_methods[method] = self.api_methods.get(method, 0) + 1


def get_active_metrics():
    return _ACTIVE_METRICS.get()


def collect_api_metrics():
    """فعال‌سازی آمار مستقل برای محدوده اجرای جاری."""
    from contextlib import contextmanager

    @contextmanager
    def collector():
        metrics = ZabbixRequestMetrics()
        token = _ACTIVE_METRICS.set(metrics)
        try:
            yield metrics
        finally:
            _ACTIVE_METRICS.reset(token)

    return collector()


def track_api_call(function):
    """ثبت زمان و تعداد API call بدون تغییر رفتار کلاینت."""
    @wraps(function)
    def wrapped(self, method, *args, **kwargs):
        metrics = get_active_metrics()
        if metrics is None:
            return function(self, method, *args, **kwargs)

        started = perf_counter()
        try:
            result = function(self, method, *args, **kwargs)
            if method == "history.get":
                metrics.record_history_response(len(result or []))
            return result
        finally:
            metrics.record_api_call(
                method,
                (perf_counter() - started) * 1000,
            )

    return wrapped
