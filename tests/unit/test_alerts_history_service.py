# -*- coding: utf-8 -*-

import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock

from application.alerts.history_service import AlertsHistoryService
from infrastructure.persistence.audit_repository import AuditRepository


class AlertsHistoryServiceTests(unittest.TestCase):

    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp_dir.cleanup)

        root = Path(self.temp_dir.name)
        self.legacy_path = root / "legacy.json"
        self.audit_repository = AuditRepository(root / "audit.jsonl")

        self.host_repository = Mock()
        self.trigger_repository = Mock()
        self.event_repository = Mock()

        self.host_repository.get_hosts_by_group.return_value = [{
            "hostid": "10",
            "host": "1050",
            "name": "Vehicle 1050",
        }]
        self.trigger_repository.get_fleet_alert_triggers.return_value = {
            ("10", "reboot"): {"triggerid": "50"},
        }
        self.event_repository.get_events.return_value = []
        self.event_repository.get_users.return_value = []

        self.service = AlertsHistoryService(
            host_repository=self.host_repository,
            trigger_repository=self.trigger_repository,
            event_repository=self.event_repository,
            audit_repository=self.audit_repository,
            legacy_audit_path=self.legacy_path,
            clock=lambda: 1795600000,
        )

    def _event(self, event_id="100", clock=1795500000, acknowledgements=None):
        return {
            "eventid": event_id,
            "objectid": "50",
            "clock": str(clock),
            "acknowledges": acknowledgements or [],
        }

    def test_empty_trigger_map_returns_vehicle_options(self):
        self.trigger_repository.get_fleet_alert_triggers.return_value = {}

        result = self.service.get_history()

        self.assertEqual(result["rows"], [])
        self.assertEqual(result["vehicle_options"], [{
            "value": "1050",
            "label": "Vehicle 1050",
        }])
        self.assertEqual(result["generated_at"], 1795600000)
        self.event_repository.get_events.assert_not_called()

    def test_unacknowledged_event_has_legacy_row_shape(self):
        self.event_repository.get_events.return_value = [
            self._event()
        ]

        result = self.service.get_history()
        row = result["rows"][0]

        self.assertEqual(row["eventid"], "100")
        self.assertEqual(row["vehicle_id"], "1050")
        self.assertEqual(row["vehicle_name"], "Vehicle 1050")
        self.assertEqual(row["alert_type"], "reboot")
        self.assertEqual(row["alert_label"], "هشدار ON/OFF")
        self.assertEqual(row["occurrence_time"], 1795500000)
        self.assertFalse(row["acknowledged"])
        self.assertIsNone(row["acknowledgement_time"])
        self.assertEqual(row["acknowledged_by"], "")
        self.assertEqual(row["acknowledged_by_name"], "—")
        self.assertEqual(row["status"], "unacknowledged")

    def test_latest_close_acknowledgement_is_selected(self):
        self.event_repository.get_events.return_value = [
            self._event(acknowledgements=[
                {"action": "1", "clock": "1795500010", "userid": "2"},
                {"action": "2", "clock": "1795500020", "userid": "3"},
                {"action": "1", "clock": "1795500030", "userid": "4"},
            ])
        ]

        result = self.service.get_history()
        row = result["rows"][0]

        self.assertTrue(row["acknowledged"])
        self.assertEqual(row["acknowledgement_time"], 1795500030)
        self.assertEqual(row["acknowledged_by"], "4")
        self.assertEqual(row["status"], "acknowledged")

    def test_new_audit_record_provides_acknowledgement_identity(self):
        self.audit_repository.append({
            "action": "alert_acknowledgement",
            "event_id": "100",
            "userid": "7",
            "username": "operator",
            "name": "Fleet Operator",
            "acknowledged_at": 1795500040,
        })
        self.event_repository.get_events.return_value = [
            self._event(acknowledgements=[
                {"action": "1", "clock": "1795500030", "userid": "4"},
            ])
        ]

        row = self.service.get_history()["rows"][0]

        self.assertEqual(row["acknowledged_by"], "7")
        self.assertEqual(row["acknowledged_by_username"], "operator")
        self.assertEqual(row["acknowledged_by_name"], "Fleet Operator")
        self.event_repository.get_users.assert_not_called()

    def test_legacy_audit_is_used_and_user_name_is_resolved(self):
        self.legacy_path.write_text(
            json.dumps({
                "100": {
                    "userid": "4",
                    "username": "",
                    "name": "",
                    "acknowledged_at": 1795500030,
                }
            }),
            encoding="utf-8",
        )
        self.event_repository.get_events.return_value = [
            self._event(acknowledgements=[
                {"action": "1", "clock": "1795500030", "userid": "4"},
            ])
        ]
        self.event_repository.get_users.return_value = [{
            "userid": "4",
            "username": "admin",
            "name": "Zabbix",
            "surname": "Administrator",
        }]

        row = self.service.get_history()["rows"][0]

        self.event_repository.get_users.assert_called_once_with(["4"])
        self.assertEqual(row["acknowledged_by_username"], "admin")
        self.assertEqual(
            row["acknowledged_by_name"],
            "Zabbix Administrator",
        )

    def test_vehicle_type_and_time_filters_are_applied(self):
        self.event_repository.get_events.return_value = [
            self._event("100", 1795500000),
            self._event("101", 1795500100),
        ]

        result = self.service.get_history({
            "vehicle_id": "1050",
            "alert_type": "reboot",
            "from": "1795500000",
            "to": "1795500000",
        })

        self.assertEqual(
            [row["eventid"] for row in result["rows"]],
            ["100"],
        )

    def test_invalid_vehicle_and_alert_type_are_rejected(self):
        with self.assertRaises(ValueError):
            self.service.get_history({"vehicle_id": "abc"})

        with self.assertRaises(ValueError):
            self.service.get_history({"alert_type": "unknown"})

    def test_invalid_date_is_rejected(self):
        with self.assertRaises(ValueError):
            self.service.get_history({"from": "not-a-date"})

    def test_naive_datetime_uses_tehran_timezone(self):
        parsed = self.service._parse_time("2026-11-25T12:00:00")
        expected = int(
            datetime_for_test("2026-11-25T08:30:00")
        )
        self.assertEqual(parsed, expected)


def datetime_for_test(value):
    from datetime import datetime, timezone
    return datetime.fromisoformat(value).replace(
        tzinfo=timezone.utc
    ).timestamp()


if __name__ == "__main__":
    unittest.main()
