"""
مسئولیت: هماهنگی بازیابی مشکلات خودرو و ارسال گزارش اعلان.

وظایف:
- دریافت مشکلات فعال از VehicleProblemService
- تولید پیام با قالب مشترک اعلان
- ساخت NotificationRequest
- تحویل درخواست به NotificationService
- انتقال اطلاعات عامل درخواست برای ثبت Audit

وابستگی‌ها:
- VehicleProblemService
- NotificationService
- NotificationRequest
- vehicle_problems_message

محدودیت‌ها:
- هیچ ارتباط مستقیمی با Zabbix یا Provider ندارد.
- تنظیمات و Secret ارائه‌دهنده را مدیریت نمی‌کند.
- ارسال فقط از طریق فراخوانی صریح send_vehicle_problems انجام می‌شود.
"""

from application.notifications.models import NotificationRequest
import re
from application.notifications.templates import vehicle_problems_message


class VehicleNotificationService:
    def __init__(
        self, problem_service, notification_service, fleet_service=None
    ):
        if not callable(getattr(problem_service, "get_active_problems", None)):
            raise TypeError("problem_service must implement get_active_problems.")

        if not callable(getattr(notification_service, "send", None)):
            raise TypeError("notification_service must implement send.")

        if fleet_service is not None and not callable(
            getattr(fleet_service, "get_vehicle", None)
        ):
            raise TypeError("fleet_service must implement get_vehicle.")

        self.problem_service = problem_service
        self.notification_service = notification_service
        self.fleet_service = fleet_service

    @staticmethod
    def _severe_instability_problem(vehicle):
        if not isinstance(vehicle, dict):
            return None

        equipment = vehicle.get("equipment") or {}
        router = equipment.get("router") or {}
        severe = router.get("severe_network_instability") or {}

        if not isinstance(severe, dict) or severe.get("severe") is not True:
            return None

        return [{
            "name": "Fleet: Severe network instability",
            "severity": 5,
            "clock": severe.get("start_clock"),
        }]

    @staticmethod
    def _filter_notification_problems(problems):
        """هنگام قطع ارتباط روتر، فقط همان مشکل را برای بله نگه می‌دارد."""
        router_disconnect_title = (
            "Mikrotik: Unavailable by ICMP ping"
        )

        def title_of(problem):
            title = (
                problem.get("name")
                or problem.get("description")
                or problem.get("event_name")
                or ""
            )
            return re.sub(
                r"^#\d+\s*:\s*",
                "",
                str(title).strip(),
            )

        disconnected = [
            problem
            for problem in problems
            if isinstance(problem, dict)
            and title_of(problem) == router_disconnect_title
        ]

        return disconnected if disconnected else problems

    def send_vehicle_problems(self, vehicle_id, actor=None):
        """گزارش مشکلات خودرو را آماده کرده و به سرویس ارسال تحویل می‌دهد."""
        vehicle_id = str(vehicle_id).strip()

        if not vehicle_id.isdigit():
            raise ValueError("شناسه خودرو معتبر نیست.")

        try:
            problems = self.problem_service.get_active_problems(vehicle_id)
            severe_problems = None
            if self.fleet_service is not None:
                vehicle = self.fleet_service.get_vehicle(vehicle_id)
                severe_problems = self._severe_instability_problem(vehicle)
        except Exception as exc:
            record_failure = getattr(
                self.notification_service,
                "record_lookup_failure",
                None,
            )
            if callable(record_failure):
                record_failure(
                    vehicle_id,
                    actor=actor,
                    error_type=type(exc).__name__,
                )
            raise

        if not isinstance(problems, list):
            raise RuntimeError("فهرست مشکلات فعال خودرو معتبر نیست.")

        if severe_problems is not None:
            notification_problems = severe_problems
        else:
            notification_problems = self._filter_notification_problems(
                problems
            )
        message = vehicle_problems_message(
            vehicle_id,
            notification_problems,
        )

        request = NotificationRequest(
            vehicle_id=vehicle_id,
            message=message,
            problem_count=len(notification_problems),
        )

        return self.notification_service.send(request, actor=actor)
