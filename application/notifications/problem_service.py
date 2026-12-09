"""
مسئولیت: بازیابی مشکلات فعال یک خودرو و آماده‌سازی متن اعلان آن.

وظایف:
- اعتبارسنجی شناسه خودرو و وضعیت Host
- دریافت Triggerهای فعال و Monitored خودرو
- دریافت Problemهای فعال از EventRepository
- اتصال شناسه Trigger و Host به خروجی Problemها
- تولید متن فارسی با قالب مشترک اعلان

وابستگی‌ها:
- HostRepository
- TriggerRepository
- EventRepository
- application.notifications.templates

محدودیت‌ها:
- تمام عملیات بازیابی فقط‌خواندنی هستند.
- هیچ اعلانی ارسال نمی‌شود.
- هیچ Event یا Triggerای تغییر داده نمی‌شود.
- ساخت Provider و تنظیمات Secret خارج از این سرویس است.
"""

from application.notifications.templates import vehicle_problems_message


class VehicleProblemService:
    def __init__(
        self,
        host_repository,
        trigger_repository,
        event_repository,
    ):
        self.host_repository = host_repository
        self.trigger_repository = trigger_repository
        self.event_repository = event_repository

    @staticmethod
    def _validate_vehicle_id(vehicle_id):
        value = str(vehicle_id).strip()
        if not value.isdigit():
            raise ValueError("شناسه خودرو معتبر نیست.")
        return value

    def get_active_problems(self, vehicle_id):
        """مشکلات فعال خودرو را با قرارداد موردنیاز قالب اعلان برمی‌گرداند."""
        vehicle_id = self._validate_vehicle_id(vehicle_id)

        host = self.host_repository.get_by_name(vehicle_id)
        if host is None:
            raise ValueError("خودرو یافت نشد.")

        host_id = str(host.get("hostid", "")).strip()
        if not host_id:
            raise RuntimeError("شناسه Host خودرو معتبر نیست.")

        if str(host.get("status", "0")) != "0":
            raise ValueError("Host خودرو غیرفعال است.")

        triggers = self.trigger_repository.get_by_host(
            host_id,
            monitored=True,
        )

        if not isinstance(triggers, list):
            raise RuntimeError("پاسخ Triggerهای خودرو معتبر نیست.")

        trigger_ids = []
        for trigger in triggers:
            if not isinstance(trigger, dict):
                continue

            trigger_id = str(trigger.get("triggerid", "")).strip()
            if trigger_id and trigger_id not in trigger_ids:
                trigger_ids.append(trigger_id)

        if not trigger_ids:
            return []

        problems = self.event_repository.get_active_problems(trigger_ids)
        if not isinstance(problems, list):
            raise RuntimeError("پاسخ Problemهای فعال معتبر نیست.")

        allowed_trigger_ids = set(trigger_ids)
        normalized = []

        for problem in problems:
            if not isinstance(problem, dict):
                continue

            trigger_id = str(problem.get("objectid", "")).strip()
            if trigger_id not in allowed_trigger_ids:
                continue

            item = dict(problem)
            item["triggerid"] = trigger_id
            item["hostid"] = host_id
            normalized.append(item)

        return normalized

    def build_message(self, vehicle_id):
        """متن فارسی مشکلات فعال خودرو را تولید می‌کند؛ بدون ارسال اعلان."""
        vehicle_id = self._validate_vehicle_id(vehicle_id)
        problems = self.get_active_problems(vehicle_id)
        return vehicle_problems_message(vehicle_id, problems)
