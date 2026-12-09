# -*- coding: utf-8 -*-
"""
مسئولیت: هماهنگی ایمن و قابل‌بازیابی تأیید هشدارهای Reboot و Overnight.
وظایف:
- اعتبارسنجی خودرو، نوع هشدار و هویت تأییدکننده
- یافتن Host و Trigger متناظر
- ثبت قصد عملیات در Outbox پیش از ACK
- بازیابی ACK از تاریخچه Eventهای Zabbix
- جلوگیری از ACK تکراری پس از توقف یا خطای پردازش
- بازیابی مستقل ارسال معوق Trapper حتی پس از بسته‌شدن Problem
- جلوگیری از ارسال Trapper در ACK ناقص یا نتیجه مبهم
- ثبت Audit برای Eventهای تأییدشده
وابستگی‌ها:
- HostRepository، TriggerRepository، EventRepository
- AcknowledgementOutboxRepository، AcknowledgementAudit
- ZabbixTrapperSender
محدودیت‌ها:
- نتیجه مبهم ACK به بررسی دستی منتقل می‌شود.
- Event ثبت‌شده در Outbox مجدداً ACK نمی‌شود.
- خطای Trapper باعث تکرار ACK نخواهد شد.
- این سرویس به‌تنهایی Worker یا زمان‌بندی ایجاد نمی‌کند.
"""

import time

from domain.alerts.policies import ALERT_KEYS


class AlertAcknowledgementService:
    def __init__(
        self,
        host_repository,
        trigger_repository,
        event_repository,
        sender,
        audit=None,
        outbox=None,
    ):
        required = (
            (host_repository, "get_by_name"),
            (trigger_repository, "get_fleet_alert_triggers"),
            (event_repository, "get_active_problems"),
            (event_repository, "acknowledge_events"),
            (event_repository, "get_events"),
            (sender, "send_value"),
            (outbox, "prepare_events"),
            (outbox, "get_event"),
            (outbox, "get_all"),
            (outbox, "set_status"),
        )

        for dependency, method in required:
            if not callable(getattr(dependency, method, None)):
                raise TypeError("Invalid dependency: %s" % method)

        if audit is not None and not callable(
            getattr(audit, "record", None)
        ):
            raise TypeError("Invalid audit.")

        self.host_repository = host_repository
        self.trigger_repository = trigger_repository
        self.event_repository = event_repository
        self.sender = sender
        self.audit = audit
        self.outbox = outbox

    @staticmethod
    def _validate_vehicle_id(vehicle_id):
        value = str(vehicle_id).strip()
        if not value.isdigit():
            raise ValueError("vehicle_id must be numeric.")
        return value

    @staticmethod
    def _validate_actor(actor):
        if not isinstance(actor, dict):
            raise ValueError(
                "A valid acknowledgement actor is required."
            )

        userid = str(actor.get("userid") or "").strip()
        username = str(actor.get("username") or "").strip()

        if not userid.isdigit() or not username:
            raise ValueError("Invalid acknowledgement actor.")

        return {
            "userid": userid,
            "username": username,
            "name": str(actor.get("name") or "").strip(),
        }

    def _record_audit(self, vehicle_id, alert_type, event_ids, actor):
        if self.audit is None:
            return []

        errors = []
        for event_id in event_ids:
            try:
                self.audit.record(
                    vehicle_id=vehicle_id,
                    alert_type=alert_type,
                    event_id=event_id,
                    actor=actor,
                )
            except Exception as error:
                errors.append(type(error).__name__)

        return errors

    def _matching_acknowledgement(self, event, record):
        if str(event.get("acknowledged", "")) != "1":
            return False

        acknowledgements = event.get("acknowledges")
        if not isinstance(acknowledgements, list):
            return False

        actor = record.get("actor") or {}
        actor_id = str(actor.get("userid", ""))

        try:
            created_at = float(record.get("created_at", 0))
        except (TypeError, ValueError):
            return False

        for acknowledgement in acknowledgements:
            if not isinstance(acknowledgement, dict):
                continue

            if str(acknowledgement.get("userid", "")) != actor_id:
                continue

            try:
                ack_clock = float(acknowledgement.get("clock", 0))
                action = int(acknowledgement.get("action", 0))
            except (TypeError, ValueError):
                continue

            if action & 1 and ack_clock >= created_at - 2:
                return True

        return False

    def _reconcile_existing_ack(self, record):
        event_id = str(record["event_id"])

        events = self.event_repository.get_events(
            [str(record["trigger_id"])],
            include_resolved=True,
        )

        matched = None
        for event in events:
            if (
                isinstance(event, dict)
                and str(event.get("eventid", "")) == event_id
                and str(event.get("objectid", ""))
                == str(record["trigger_id"])
            ):
                matched = event
                break

        if matched and self._matching_acknowledgement(matched, record):
            self.outbox.set_status(
                event_id,
                "trapper_pending",
                {"reconciled_from_zabbix": True},
            )
            return "trapper_pending"

        self.outbox.set_status(
            event_id,
            "manual_review",
            {"reason": "acknowledgement_result_ambiguous"},
        )
        return "manual_review"

    def _get_vehicle_records(self, vehicle_id, alert_type):
        events = self.outbox.get_all()["events"]
        return {
            event_id: record
            for event_id, record in events.items()
            if (
                str(record.get("vehicle_id")) == vehicle_id
                and record.get("alert_type") == alert_type
            )
        }

    def _dispatch_pending(self, vehicle_id, alert_type, event_ids=None):
        records = self._get_vehicle_records(vehicle_id, alert_type)

        pending_ids = [
            event_id
            for event_id, record in records.items()
            if (
                record.get("status") == "trapper_pending"
                and (
                    event_ids is None
                    or event_id in event_ids
                )
            )
        ]

        if not pending_ids:
            return {
                "sent": False,
                "event_ids": [],
                "error_type": None,
            }

        try:
            self.sender.send_value(
                vehicle_id,
                ALERT_KEYS[alert_type],
                0,
            )
        except Exception as error:
            return {
                "sent": False,
                "event_ids": pending_ids,
                "error_type": type(error).__name__,
            }

        for event_id in pending_ids:
            self.outbox.set_status(
                event_id,
                "sent",
                {"trapper_sent_at": time.time()},
            )

        return {
            "sent": True,
            "event_ids": pending_ids,
            "error_type": None,
        }

    def _result_for_records(
        self,
        vehicle_id,
        alert_type,
        event_ids,
        dispatch,
        audit_errors=None,
    ):
        all_records = self._get_vehicle_records(
            vehicle_id, alert_type
        )
        records = {
            event_id: all_records[event_id]
            for event_id in event_ids
            if event_id in all_records
        }

        statuses = {
            record["status"] for record in records.values()
        }

        if "manual_review" in statuses:
            reason = "manual_review_required"
        elif "ack_pending" in statuses:
            reason = "acknowledgement_pending"
        elif "trapper_pending" in statuses:
            reason = "acknowledged_trapper_failed"
        elif statuses == {"sent"}:
            reason = "acknowledged"
        else:
            reason = "no_new_acknowledgement"

        return {
            "success": not bool(
                statuses.intersection(
                    {"ack_pending", "manual_review"}
                )
            ),
            "reason": reason,
            "acknowledged_event_ids": [
                event_id
                for event_id, record in records.items()
                if record["status"] in ("trapper_pending", "sent")
            ],
            "trapper_sent": dispatch["sent"],
            "trapper_error_type": dispatch["error_type"],
            "manual_review_event_ids": [
                event_id
                for event_id, record in records.items()
                if record["status"] == "manual_review"
            ],
            "audit_errors": audit_errors or [],
        }

    def acknowledge(
        self,
        vehicle_id,
        alert_type="reboot",
        acknowledged_by=None,
    ):
        vehicle_id = self._validate_vehicle_id(vehicle_id)

        if alert_type not in ALERT_KEYS:
            raise ValueError("Unsupported alert_type.")

        actor = self._validate_actor(acknowledged_by)

        host = self.host_repository.get_by_name(vehicle_id)
        if not host:
            return self._failure("vehicle_not_found")

        if str(host.get("status", "")) != "0":
            return self._failure("vehicle_disabled")

        host_id = str(host.get("hostid") or "").strip()
        if not host_id.isdigit():
            return self._failure("invalid_host")

        trigger_map = self.trigger_repository.get_fleet_alert_triggers(
            [host_id]
        )
        trigger = trigger_map.get((host_id, alert_type))
        if not trigger:
            return self._failure("trigger_not_found")

        trigger_id = str(trigger.get("triggerid") or "").strip()
        if not trigger_id.isdigit():
            return self._failure("invalid_trigger")

        # ابتدا عملیات نیمه‌تمام قبلی را بازیابی می‌کنیم.
        # این مسیر به وجود Problem فعال وابسته نیست.
        existing = self._get_vehicle_records(vehicle_id, alert_type)

        for event_id, record in existing.items():
            if (
                str(record.get("trigger_id")) != trigger_id
                or record.get("status") != "ack_pending"
            ):
                continue

            self._reconcile_existing_ack(record)

        existing = self._get_vehicle_records(vehicle_id, alert_type)

        manual_ids = [
            event_id
            for event_id, record in existing.items()
            if (
                str(record.get("trigger_id")) == trigger_id
                and record.get("status") == "manual_review"
            )
        ]

        if manual_ids:
            return self._result_for_records(
                vehicle_id,
                alert_type,
                manual_ids,
                {
                    "sent": False,
                    "event_ids": [],
                    "error_type": None,
                },
            )

        # ابتدا ارسال‌های تأییدشده قبلی را تکمیل می‌کنیم.
        pending_ids = [
            event_id
            for event_id, record in existing.items()
            if (
                str(record.get("trigger_id")) == trigger_id
                and record.get("status") == "trapper_pending"
            )
        ]

        if pending_ids:
            dispatch = self._dispatch_pending(
                vehicle_id,
                alert_type,
                set(pending_ids),
            )

            if not dispatch["sent"]:
                return self._result_for_records(
                    vehicle_id,
                    alert_type,
                    pending_ids,
                    dispatch,
                )

        # فقط پس از پاک‌شدن ارسال‌های معوق، سراغ Problem جدید می‌رویم.
        problems = self.event_repository.get_active_problems(
            [trigger_id]
        )

        event_ids = []
        for problem in problems or []:
            if not isinstance(problem, dict):
                continue
            if str(problem.get("objectid") or "") != trigger_id:
                continue

            event_id = str(problem.get("eventid") or "").strip()
            if event_id.isdigit() and event_id not in event_ids:
                event_ids.append(event_id)

        # Eventهای قبلی، حتی اگر هنوز Problem فعال باشند،
        # نباید دوباره ACK شوند.
        new_event_ids = [
            event_id
            for event_id in event_ids
            if event_id not in existing
        ]

        if not new_event_ids:
            if pending_ids:
                return self._result_for_records(
                    vehicle_id,
                    alert_type,
                    pending_ids,
                    {
                        "sent": True,
                        "event_ids": pending_ids,
                        "error_type": None,
                    },
                )
            return self._failure("no_new_active_problem")

        # ثبت قصد عملیات پیش از هر درخواست تغییردهنده.
        records = self.outbox.prepare_events(
            vehicle_id=vehicle_id,
            alert_type=alert_type,
            trigger_id=trigger_id,
            event_ids=new_event_ids,
            actor=actor,
        )

        # فقط Eventهای تازه ثبت‌شده برای ACK ارسال می‌شوند.
        registered_ids = [
            record["event_id"] for record in records
        ]

        acknowledged = self.event_repository.acknowledge_events(
            registered_ids
        )
        acknowledged_ids = list(dict.fromkeys(
            str(value) for value in acknowledged
        ))

        if any(not value.isdigit() for value in acknowledged_ids):
            raise RuntimeError("Invalid acknowledged event IDs.")

        if not set(acknowledged_ids).issubset(set(registered_ids)):
            raise RuntimeError(
                "Zabbix returned unexpected event IDs."
            )

        audit_errors = self._record_audit(
            vehicle_id,
            alert_type,
            acknowledged_ids,
            actor,
        )

        # ACK ناقص: هیچ Event از این عملیات به Trapper نمی‌رود.
        if set(acknowledged_ids) != set(registered_ids):
            for event_id in registered_ids:
                self.outbox.set_status(
                    event_id,
                    "manual_review",
                    {"reason": "partial_acknowledgement"},
                )

            return self._result_for_records(
                vehicle_id,
                alert_type,
                registered_ids,
                {
                    "sent": False,
                    "event_ids": [],
                    "error_type": None,
                },
                audit_errors,
            )

        for event_id in registered_ids:
            self.outbox.set_status(
                event_id,
                "trapper_pending",
                {"ack_confirmed_by_api": True},
            )

        dispatch = self._dispatch_pending(
            vehicle_id,
            alert_type,
            set(registered_ids),
        )

        return self._result_for_records(
            vehicle_id,
            alert_type,
            registered_ids,
            dispatch,
            audit_errors,
        )

    @staticmethod
    def _failure(reason):
        return {
            "success": False,
            "reason": reason,
            "acknowledged_event_ids": [],
            "trapper_sent": False,
        }
