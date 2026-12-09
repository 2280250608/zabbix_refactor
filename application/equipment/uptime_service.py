# -*- coding: utf-8 -*-
"""
مسئولیت: فراهم‌کردن سرویس کاربردی دریافت و محاسبه Uptime روتر.
وظایف:
- دریافت Itemهای فعال Host از HealthRepository
- واگذاری محاسبه به محاسبه‌گر مستقل Domain
- ارائه نتیجه استاندارد Uptime به سرویس‌های مصرف‌کننده

وابستگی‌ها:
- HealthRepository
- domain.equipment.uptime

محدودیت‌ها:
- فقط عملیات خواندنی انجام می‌دهد.
- هیچ API Client مستقلی ایجاد نمی‌کند.
- هیچ وضعیت یا هشداری ذخیره یا ارسال نمی‌کند.
"""

from domain.equipment.uptime import get_router_uptime_info
from infrastructure.zabbix.repositories.health_repository import HealthRepository


class RouterUptimeService:
    def __init__(self, repository=None, clock=None, max_age_seconds=180):
        self.repository = repository or HealthRepository()
        self.clock = clock
        self.max_age_seconds = max_age_seconds

    def get_uptime(self, host_id):
        items = self.repository.get_host_items(host_id)

        return get_router_uptime_info(
            items,
            now=self.clock,
            max_age_seconds=self.max_age_seconds,
        )
