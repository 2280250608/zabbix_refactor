# -*- coding: utf-8 -*-
"""سرویس فقط‌خواندنی تاریخچه هشدارهای ناوگان."""

import json
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path

from domain.alerts.policies import ALERT_KEYS, ALERT_LABELS


TEHRAN_TZ = timezone(timedelta(hours=3, minutes=30))
LEGACY_AUDIT_PATH = Path(
    "/opt/zabbix-monitoring/dashboard/alert_acknowledgements.json"
)


class AlertsHistoryService:
    def __init__(
        self,
        host_repository,
        trigger_repository,
        event_repository,
        audit_repository,
        legacy_audit_path=LEGACY_AUDIT_PATH,
        clock=None,
    ):
        self.host_repository = host_repository
        self.trigger_repository = trigger_repository
        self.event_repository = event_repository
        self.audit_repository = audit_repository
        self.legacy_audit_path = Path(legacy_audit_path)
        self.clock = clock or time.time

    @staticmethod
    def _parse_time(value):
        value = str(value or "").strip()
        if not value:
            return None

        try:
            if value.isdigit():
                return int(value)

            parsed = datetime.fromisoformat(value)
            if parsed.tzinfo is None:
                parsed = parsed.replace(tzinfo=TEHRAN_TZ)
            return int(parsed.timestamp())
        except (TypeError, ValueError, OverflowError):
            raise ValueError("Invalid report date/time: %s" % value)

    @staticmethod
    def _load_legacy_audit(path):
        try:
            with path.open("r", encoding="utf-8") as handle:
                result = json.load(handle)
            return result if isinstance(result, dict) else {}
        except (OSError, ValueError, TypeError):
            return {}

    @staticmethod
    def _acknowledgement_user_info(users):
        result = {}
        for user in users or []:
            userid = str(user.get("userid") or "")
            if not userid:
                continue
            username = str(user.get("username") or "")
            full_name = " ".join(
                part for part in (
                    str(user.get("name") or "").strip(),
                    str(user.get("surname") or "").strip(),
                ) if part
            )
            result[userid] = {
                "username": username,
                "name": full_name,
            }
        return result

    def get_history(self, params=None):
        params = params or {}
        vehicle_filter = str(params.get("vehicle_id") or "").strip()
        type_filter = str(params.get("alert_type") or "").strip()
        from_clock = self._parse_time(params.get("from"))
        to_clock = self._parse_time(params.get("to"))

        if vehicle_filter and not vehicle_filter.isdigit():
            raise ValueError("Invalid vehicle ID")
        if type_filter and type_filter not in ALERT_KEYS:
            raise ValueError("Invalid alert type")

        hosts = self.host_repository.get_hosts_by_group()
        host_by_id = {
            str(host["hostid"]): host
            for host in hosts
        }
        vehicle_options = [
            {
                "value": str(host["host"]),
                "label": host["name"],
            }
            for host in hosts
        ]

        trigger_map = self.trigger_repository.get_fleet_alert_triggers(
            list(host_by_id.keys())
        )
        trigger_info = {
            str(entry["triggerid"]): (str(host_id), alert_type)
            for (host_id, alert_type), entry in trigger_map.items()
        }

        if not trigger_info:
            return {
                "rows": [],
                "vehicle_options": vehicle_options,
                "generated_at": int(self.clock()),
            }

        events = self.event_repository.get_events(
            list(trigger_info.keys()),
            limit=10000,
            include_resolved=False,
        )

        # Audit قدیمی فقط برای سازگاری خوانده می‌شود؛ هیچ تغییری در آن نمی‌دهیم.
        acknowledgement_audit = self._load_legacy_audit(
            self.legacy_audit_path
        )

        # سوابق جدید در صورت وجود، بر داده قدیمی همان Event اولویت دارند.
        for record in self.audit_repository.list_records():
            if record.get("action") == "alert_acknowledgement":
                event_id = str(record.get("event_id") or "")
                if event_id:
                    acknowledgement_audit[event_id] = record

        rows = []
        legacy_ack_userids = set()

        for event in events:
            info = trigger_info.get(str(event.get("objectid")))
            if not info:
                continue

            host_id, alert_type = info
            host = host_by_id.get(host_id)
            if not host:
                continue

            vehicle_id = str(host.get("host", ""))
            event_clock = int(event.get("clock") or 0)

            if vehicle_filter and vehicle_id != vehicle_filter:
                continue
            if type_filter and alert_type != type_filter:
                continue
            if from_clock is not None and event_clock < from_clock:
                continue
            if to_clock is not None and event_clock > to_clock:
                continue

            acknowledgements = event.get("acknowledges") or []
            close_acks = []
            for acknowledgement in acknowledgements:
                try:
                    if int(acknowledgement.get("action") or 0) & 1:
                        close_acks.append(acknowledgement)
                except (TypeError, ValueError):
                    continue

            close_ack = (
                max(
                    close_acks,
                    key=lambda item: int(item.get("clock") or 0),
                )
                if close_acks else None
            )

            event_id = str(event.get("eventid") or "")
            audit_entry = acknowledgement_audit.get(event_id) or {}

            acknowledged_by = (
                str(audit_entry.get("userid") or "")
                or (
                    str(close_ack.get("userid") or "")
                    if close_ack else ""
                )
            )
            acknowledged_by_username = str(
                audit_entry.get("username") or ""
            )
            acknowledged_by_name = str(
                audit_entry.get("name") or ""
            )

            if close_ack and acknowledged_by and not acknowledged_by_username:
                legacy_ack_userids.add(acknowledged_by)

            rows.append({
                "eventid": event_id,
                "vehicle_id": vehicle_id,
                "vehicle_name": host.get("name", ""),
                "alert_type": alert_type,
                "alert_label": ALERT_LABELS[alert_type],
                "occurrence_time": event_clock,
                "acknowledged": bool(close_ack),
                "acknowledgement_time": (
                    int(close_ack.get("clock") or 0)
                    if close_ack else None
                ),
                "acknowledged_by": acknowledged_by,
                "acknowledged_by_username": acknowledged_by_username,
                "acknowledged_by_name": acknowledged_by_name,
                "status": (
                    "acknowledged" if close_ack else "unacknowledged"
                ),
            })

        user_names = {}
        if legacy_ack_userids:
            try:
                user_names = self._acknowledgement_user_info(
                    self.event_repository.get_users(
                        sorted(legacy_ack_userids)
                    )
                )
            except Exception:
                # مانند Legacy، خطای lookup نباید کل گزارش را متوقف کند.
                user_names = {}

        for row in rows:
            if not row["acknowledged"]:
                row["acknowledged_by_name"] = "—"
                continue

            userid = row["acknowledged_by"]
            user_info = user_names.get(userid, {})

            if not row["acknowledged_by_username"]:
                row["acknowledged_by_username"] = user_info.get(
                    "username", ""
                )

            if not row["acknowledged_by_name"]:
                row["acknowledged_by_name"] = (
                    user_info.get("name")
                    or user_info.get("username")
                    or ("شناسه " + userid if userid else "نامشخص")
                )

            if not row["acknowledged_by_name"]:
                row["acknowledged_by_name"] = "نامشخص"

        return {
            "rows": rows,
            "vehicle_options": vehicle_options,
            "generated_at": int(self.clock()),
        }
