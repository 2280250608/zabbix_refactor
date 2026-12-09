"""
مسئولیت: ثبت تخصصی سوابق ارسال اعلان خودرو.

وظایف:
- ثبت نتیجه موفق یا ناموفق ارسال اعلان
- ثبت شناسه خودرو، ارائه‌دهنده، تعداد مشکلات و مشخصات غیرمحرمانه کاربر
- استفاده از مخزن عمومی Audit برای نوشتن امن و هم‌زمان

وابستگی‌ها:
- infrastructure.persistence.audit_repository.AuditRepository

محدودیت‌ها:
- این کلاس پیام ارسال نمی‌کند.
- اطلاعات Token، Password و اعتبارنامه‌ها را دریافت یا ذخیره نمی‌کند.
- خطاهای ذخیره‌سازی به فراخواننده اعلام می‌شوند.
"""

from infrastructure.persistence.audit_repository import AuditRepository


class NotificationAudit:
    def __init__(self, repository):
        if not isinstance(repository, AuditRepository):
            raise TypeError("repository must be an AuditRepository.")
        self.repository = repository

    def record(
        self,
        vehicle_id,
        provider,
        problem_count,
        status,
        sent,
        actor=None,
        error_type=None,
        notification_type="vehicle_problems",
        notification_id=None,
    ):
        if not str(vehicle_id).isdigit():
            raise ValueError("vehicle_id must be numeric.")

        if not isinstance(provider, str) or not provider.strip():
            raise ValueError("provider must not be empty.")

        if (
            isinstance(problem_count, bool)
            or not isinstance(problem_count, int)
            or problem_count < 0
        ):
            raise ValueError("problem_count must be non-negative.")

        if (
            not isinstance(notification_type, str)
            or not notification_type.strip()
        ):
            raise ValueError("notification_type must not be empty.")

        if notification_id is not None and (
            not isinstance(notification_id, str)
            or not notification_id.strip()
        ):
            raise ValueError("notification_id must be a non-empty string.")

        if status not in ("success", "failed"):
            raise ValueError("Invalid notification audit status.")

        if not isinstance(sent, bool):
            raise ValueError("sent must be boolean.")

        if sent and status != "success":
            raise ValueError("Failed audit record cannot be sent.")

        record = {
            "action": "notification_send",
            "vehicle_id": str(vehicle_id),
            "provider": provider,
            "problem_count": problem_count,
            "status": status,
            "sent": sent,
            "notification_type": notification_type,
        }

        if notification_id is not None:
            record["notification_id"] = notification_id

        if isinstance(actor, dict):
            user_id = actor.get("user_id")
            username = actor.get("username")
            full_name = actor.get("full_name")

            if user_id is not None and str(user_id).isdigit():
                record["user_id"] = str(user_id)

            if isinstance(username, str) and username.strip():
                record["username"] = username.strip()

            if isinstance(full_name, str) and full_name.strip():
                record["full_name"] = full_name.strip()

        if error_type:
            if not isinstance(error_type, str):
                raise ValueError("error_type must be a string.")
            record["error_type"] = error_type[:128]

        return self.repository.append(record)
