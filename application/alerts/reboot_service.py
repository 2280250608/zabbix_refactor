# -*- coding: utf-8 -*-
"""
مسئولیت: هماهنگی تشخیص هشدارهای Reboot و Overnight ناوگان.

وظایف:
- کشف خودروهای فعال و Host متناظر آن‌ها در Zabbix
- دریافت Triggerهای اختصاصی هشدار ناوگان و Problemهای فعال
- دریافت Uptime و اجرای سیاست Domain
- ثبت نمونه‌های جدید و نگهداری هشدارهای تشخیص‌داده‌شده ولی ارسال‌نشده
- ارائه وضعیت هشدارهای فعال بر اساس Problemهای واقعی Zabbix

وابستگی‌ها:
- HostRepository
- TriggerRepository
- EventRepository
- RouterUptimeService
- RebootAlertStateRepository
- domain.alerts.reboot_policy

محدودیت‌ها:
- فقط خواندن از Zabbix انجام می‌دهد.
- هیچ Eventای را تأیید نمی‌کند.
- هیچ Trapper یا پیام اعلانی ارسال نمی‌کند.
- نشانگر ارسال موفق هشدار را تغییر نمی‌دهد.
- فیلدهای ناشناخته وضعیت قبلی را حفظ می‌کند.
"""

from application.equipment.uptime_service import RouterUptimeService
from domain.alerts.reboot_policy import evaluate_reboot_alerts
from infrastructure.persistence.reboot_alert_state_repository import (
    RebootAlertStateRepository,
)
from infrastructure.zabbix.repositories.event_repository import EventRepository
from infrastructure.zabbix.repositories.host_repository import HostRepository
from infrastructure.zabbix.repositories.trigger_repository import (
    TriggerRepository,
)


class RebootAlertService:
    def __init__(
        self,
        host_repository=None,
        trigger_repository=None,
        event_repository=None,
        uptime_service=None,
        state_repository=None,
    ):
        self.host_repository = host_repository or HostRepository()
        self.trigger_repository = trigger_repository or TriggerRepository()
        self.event_repository = event_repository or EventRepository()
        self.uptime_service = uptime_service or RouterUptimeService()
        self.state_repository = state_repository or RebootAlertStateRepository(
            path="run/router_reboot_alerts.json"
        )

    @staticmethod
    def _active_problem_map(problems):
        result = {}

        for problem in problems or []:
            if not isinstance(problem, dict):
                continue

            trigger_id = str(problem.get("objectid") or "").strip()
            if trigger_id and trigger_id not in result:
                result[trigger_id] = problem

        return result

    @staticmethod
    def _active_alert(problem, alert_type):
        if not problem:
            return {"active": False}

        return {
            "active": True,
            "eventid": str(problem.get("eventid") or ""),
            "detected_at": problem.get("clock"),
            "alert_type": alert_type,
        }

    @staticmethod
    def _preserve_unsent_markers(record, previous_record):
        """
        سیاست Domain نامزد هشدار را تشخیص می‌دهد؛
        تا پیش از ارسال موفق، نشانگر ارسال‌شده نباید تغییر کند.
        """
        for field in (
            "last_reboot_alert_boot",
            "last_overnight_alert_boot",
        ):
            record[field] = previous_record.get(field)

        return record

    @staticmethod
    def _merge_pending_alerts(record, alert_types):
        pending = record.get("pending_alerts")
        if not isinstance(pending, dict):
            pending = {}

        boot_timestamp = record.get("last_boot_timestamp")
        sample_clock = record.get("last_sample_clock")

        for alert_type in alert_types:
            pending.setdefault(alert_type, {
                "boot_timestamp": boot_timestamp,
                "detected_at": sample_clock,
            })

        record["pending_alerts"] = pending
        return record

    def run_once(self):
        """
        یک چرخه خواندنی اجرا می‌کند.

        خطاهای Repository یا دریافت اطلاعات متوقف‌کننده چرخه هستند
        و به‌صورت پنهانی نادیده گرفته نمی‌شوند.
        """
        vehicle_ids = self.host_repository.get_active_vehicle_ids()

        hosts = []
        for vehicle_id in vehicle_ids:
            host = self.host_repository.get_by_name(vehicle_id)
            if not host or str(host.get("status")) != "0":
                continue

            host_id = str(host.get("hostid") or "").strip()
            if not host_id:
                continue

            hosts.append({
                "vehicle_id": str(vehicle_id),
                "host_id": host_id,
            })

        host_ids = [host["host_id"] for host in hosts]
        trigger_map = self.trigger_repository.get_fleet_alert_triggers(
            host_ids
        )

        trigger_ids = list({
            str(trigger.get("triggerid"))
            for trigger in trigger_map.values()
            if isinstance(trigger, dict) and trigger.get("triggerid")
        })

        problems = self.event_repository.get_active_problems(trigger_ids)
        active_problems = self._active_problem_map(problems)

        results = []
        detected_count = 0
        pending_count = 0

        for host in hosts:
            vehicle_id = host["vehicle_id"]
            host_id = host["host_id"]

            reboot_trigger = trigger_map.get((host_id, "reboot"))
            overnight_trigger = trigger_map.get((host_id, "overnight"))

            reboot_trigger_id = (
                str(reboot_trigger["triggerid"])
                if reboot_trigger else None
            )
            overnight_trigger_id = (
                str(overnight_trigger["triggerid"])
                if overnight_trigger else None
            )

            reboot_problem = active_problems.get(reboot_trigger_id)
            overnight_problem = active_problems.get(overnight_trigger_id)

            previous_record = (
                self.state_repository.get_vehicle(vehicle_id) or {}
            )

            uptime = self.uptime_service.get_uptime(host_id)

            evaluation = evaluate_reboot_alerts(
                uptime=uptime,
                previous_record=previous_record,
                reboot_trigger_exists=bool(reboot_trigger),
                overnight_trigger_exists=bool(overnight_trigger),
                reboot_problem_active=bool(reboot_problem),
                overnight_problem_active=bool(overnight_problem),
            )

            if uptime.get("fresh") is True:
                record = evaluation["record"]
                self._preserve_unsent_markers(record, previous_record)
                self._merge_pending_alerts(record, evaluation["alerts"])

                if evaluation["changed"] or record != previous_record:
                    self.state_repository.save_vehicle(vehicle_id, record)
            else:
                # نمونه منقضی‌شده نباید وضعیت پایدار خودرو را تغییر دهد.
                record = dict(previous_record)

            pending = record.get("pending_alerts", {})
            if not isinstance(pending, dict):
                pending = {}

            detected_count += len(evaluation["alerts"])
            pending_count += len(pending)

            results.append({
                "vehicle_id": vehicle_id,
                "host_id": host_id,
                "reboot_alert": self._active_alert(
                    reboot_problem, "reboot"
                ),
                "overnight_alert": self._active_alert(
                    overnight_problem, "overnight"
                ),
                "newly_detected": list(evaluation["alerts"]),
                "pending_alerts": pending,
                "sample_updated": bool(evaluation["changed"]),
            })

        return {
            "vehicle_count": len(hosts),
            "detected_count": detected_count,
            "pending_count": pending_count,
            "active_problem_count": len(active_problems),
            "vehicles": results,
        }
