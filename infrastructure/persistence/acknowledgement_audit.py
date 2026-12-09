# -*- coding: utf-8 -*-
"""
مسئولیت: ثبت Audit تأیید هشدارهای ناوگان.
وظایف:
- ثبت جداگانه تأیید هر Event
- ثبت هویت کاربر و زمان تأیید
- استفاده از AuditRepository مشترک
وابستگی‌ها: AuditRepository
محدودیت: خطای Audit نباید نتیجه عملیات ACK در Zabbix را تغییر دهد.
"""

from infrastructure.persistence.audit_repository import AuditRepository


class AcknowledgementAudit:
    """ثبت سوابق تأیید Eventها بدون ذخیره اطلاعات محرمانه."""

    def __init__(self, repository):
        if not isinstance(repository, AuditRepository):
            raise TypeError("repository must be an AuditRepository.")
        self.repository = repository

    def record(self, vehicle_id, alert_type, event_id, actor):
        if not isinstance(actor, dict):
            raise ValueError("actor must be a dictionary.")

        userid = str(actor.get("userid") or "").strip()
        username = str(actor.get("username") or "").strip()

        if not userid.isdigit() or not username:
            raise ValueError("A valid actor identity is required.")

        name = str(actor.get("name") or "").strip()

        return self.repository.append({
            "action": "alert_acknowledgement",
            "vehicle_id": str(vehicle_id),
            "alert_type": str(alert_type),
            "event_id": str(event_id),
            "userid": userid,
            "username": username,
            "name": name,
            "acknowledged_at": __import__("time").time().__int__(),
        })
