# -*- coding: utf-8 -*-
"""
مسئولیت: نگهداری وضعیت پایدار عملیات تأیید هشدار و ارسال Trapper.
وظایف:
- ثبت قصد تأیید هر Event پیش از درخواست به Zabbix
- نگهداری هویت کاربر و مشخصات عملیات برای بازیابی پس از توقف پردازش
- مدیریت وضعیت‌های انتظار ACK، انتظار Trapper، ارسال موفق و بررسی دستی
- جلوگیری از بازنشانی وضعیت Eventهای قبلاً پردازش‌شده
- به‌روزرسانی اتمیک و ایمن در برابر اجرای هم‌زمان
وابستگی‌ها: JSONStore و کتابخانه استاندارد Python.
محدودیت‌ها:
- این Repository هیچ درخواست شبکه‌ای به Zabbix یا Trapper ارسال نمی‌کند.
- تشخیص نتیجه واقعی ACK بر عهده Application Service است.
- رکوردهای ارسال‌شده برای جلوگیری از ارسال تکراری حفظ می‌شوند.
"""

import copy
import time

from infrastructure.persistence.json_store import JSONStore, PersistenceError


class AcknowledgementOutboxRepository:
    STATUSES = (
        "ack_pending",
        "trapper_pending",
        "sent",
        "manual_review",
    )

    def __init__(self, path=None, store=None):
        if store is None and path is None:
            raise ValueError("A persistence path or JSONStore is required.")
        self.store = store or JSONStore(path, file_mode=0o600)

    @staticmethod
    def _validate_event_id(event_id):
        value = str(event_id).strip()
        if not value.isdigit():
            raise ValueError("Event ID must be numeric.")
        return value

    @staticmethod
    def _validate_state(state):
        if not isinstance(state, dict):
            raise PersistenceError("Acknowledgement outbox must be an object.")

        if state.get("version") != 1:
            raise PersistenceError("Unsupported acknowledgement outbox version.")

        events = state.get("events")
        if not isinstance(events, dict):
            raise PersistenceError("Acknowledgement outbox events must be an object.")

        for event_id, record in events.items():
            if not str(event_id).isdigit() or not isinstance(record, dict):
                raise PersistenceError("Invalid acknowledgement outbox record.")
            if record.get("status") not in AcknowledgementOutboxRepository.STATUSES:
                raise PersistenceError("Invalid acknowledgement outbox status.")

        return state

    def get_all(self):
        state = self.store.read(default={"version": 1, "events": {}})
        self._validate_state(state)
        return copy.deepcopy(state)

    def get_event(self, event_id):
        event_id = self._validate_event_id(event_id)
        return copy.deepcopy(self.get_all()["events"].get(event_id))

    def get_pending_events(self):
        events = self.get_all()["events"]
        return [
            copy.deepcopy(record)
            for record in events.values()
            if record.get("status") in ("ack_pending", "trapper_pending")
        ]

    def prepare_events(
        self,
        vehicle_id,
        alert_type,
        trigger_id,
        event_ids,
        actor,
        created_at=None,
    ):
        vehicle_id = str(vehicle_id).strip()
        trigger_id = str(trigger_id).strip()

        if not vehicle_id.isdigit():
            raise ValueError("Vehicle ID must be numeric.")
        if not trigger_id.isdigit():
            raise ValueError("Trigger ID must be numeric.")
        if alert_type not in ("reboot", "overnight"):
            raise ValueError("Unsupported alert type.")
        if not isinstance(actor, dict):
            raise ValueError("Actor must be a dictionary.")

        userid = str(actor.get("userid") or "").strip()
        username = str(actor.get("username") or "").strip()
        name = str(actor.get("name") or "").strip()

        if not userid.isdigit() or not username:
            raise ValueError("A valid acknowledgement actor is required.")

        normalized_ids = []
        for value in event_ids:
            event_id = self._validate_event_id(value)
            if event_id not in normalized_ids:
                normalized_ids.append(event_id)

        if not normalized_ids:
            raise ValueError("At least one Event ID is required.")

        timestamp = float(created_at if created_at is not None else time.time())
        actor_record = {
            "userid": userid,
            "username": username,
            "name": name,
        }

        def updater(state):
            if state is None:
                state = {"version": 1, "events": {}}
            self._validate_state(state)

            events = state["events"]

            for event_id in normalized_ids:
                existing = events.get(event_id)
                if existing is None:
                    continue

                same_operation = (
                    str(existing.get("vehicle_id")) == vehicle_id
                    and existing.get("alert_type") == alert_type
                    and str(existing.get("trigger_id")) == trigger_id
                    and existing.get("actor") == actor_record
                )
                if not same_operation:
                    raise PersistenceError(
                        "Event ID already belongs to another acknowledgement."
                    )

            for event_id in normalized_ids:
                if event_id not in events:
                    events[event_id] = {
                        "event_id": event_id,
                        "vehicle_id": vehicle_id,
                        "alert_type": alert_type,
                        "trigger_id": trigger_id,
                        "actor": copy.deepcopy(actor_record),
                        "status": "ack_pending",
                        "created_at": timestamp,
                        "updated_at": timestamp,
                    }

            return state

        updated = self.store.update(
            updater,
            default={"version": 1, "events": {}},
        )
        return [
            copy.deepcopy(updated["events"][event_id])
            for event_id in normalized_ids
        ]

    def set_status(self, event_id, status, details=None):
        event_id = self._validate_event_id(event_id)
        if status not in self.STATUSES:
            raise ValueError("Unsupported outbox status.")
        if details is not None and not isinstance(details, dict):
            raise TypeError("Outbox details must be a dictionary.")

        updated_record = {}

        def updater(state):
            nonlocal updated_record

            if state is None:
                state = {"version": 1, "events": {}}
            self._validate_state(state)

            record = state["events"].get(event_id)
            if record is None:
                raise KeyError("Event is not registered in acknowledgement outbox.")

            current = record["status"]
            allowed = {
                "ack_pending": ("trapper_pending", "manual_review"),
                "trapper_pending": ("sent", "manual_review"),
                "sent": (),
                "manual_review": (),
            }

            if status != current and status not in allowed[current]:
                raise PersistenceError(
                    "Invalid acknowledgement outbox status transition."
                )

            record["status"] = status
            record["updated_at"] = time.time()

            if details:
                safe_details = copy.deepcopy(details)
                record.setdefault("details", {}).update(safe_details)

            updated_record = copy.deepcopy(record)
            return state

        self.store.update(updater, default={"version": 1, "events": {}})
        return updated_record
