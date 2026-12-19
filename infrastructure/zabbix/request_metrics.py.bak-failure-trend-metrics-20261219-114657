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
            return function(self, method, *args, **kwargs)
        finally:
            metrics.record_api_call(
                method,
                (perf_counter() - started) * 1000,
            )

    return wrapped
