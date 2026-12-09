# -*- coding: utf-8 -*-
"""
مسئولیت: آزمون ایمنی و بازیابی سرویس تأیید هشدار ناوگان.
وظایف:
- بررسی ACK موفق و ناقص
- بررسی جلوگیری از ACK تکراری
- بررسی بازیابی ACK از تاریخچه Zabbix
- بررسی تلاش مجدد Trapper با Outbox پایدار
- بررسی بازیابی ارسال معوق پس از بسته‌شدن Problem
- بررسی جداسازی خطاهای Audit و Trapper
وابستگی‌ها: unittest، Mock، tempfile و AcknowledgementOutboxRepository
محدودیت:
- تمام داده‌های Outbox در پوشه موقت ساخته می‌شوند.
- هیچ درخواست واقعی به Zabbix یا Trapper ارسال نمی‌شود.
"""

import tempfile
import time
import unittest
from pathlib import Path
from unittest.mock import Mock

from application.alerts.acknowledgement_service import (
    AlertAcknowledgementService,
)
from infrastructure.persistence.acknowledgement_outbox_repository import (
    AcknowledgementOutboxRepository,
)


class AcknowledgementServiceTests(unittest.TestCase):

    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.outbox_path = str(
            Path(self.temp_dir.name) / "ack_outbox.json"
        )
        self.outbox = AcknowledgementOutboxRepository(
            path=self.outbox_path
        )

        self.hosts = Mock()
        self.triggers = Mock()
        self.events = Mock()
        self.sender = Mock()
        self.audit = Mock()

        self.hosts.get_by_name.return_value = {
            "hostid": "10648",
            "host": "1050",
            "status": "0",
        }
        self.triggers.get_fleet_alert_triggers.return_value = {
            ("10648", "reboot"): {"triggerid": "501"},
        }
        self.events.get_active_problems.return_value = [
            {"eventid": "9001", "objectid": "501"},
            {"eventid": "9002", "objectid": "501"},
        ]
        self.events.acknowledge_events.return_value = [
            "9001", "9002"
        ]
        self.events.get_events.return_value = []

        self.actor = {
            "userid": "3",
            "username": "operator",
            "name": "Fleet Operator",
        }

        self.service = self._make_service()

    def tearDown(self):
        self.temp_dir.cleanup()

    def _make_service(self):
        return AlertAcknowledgementService(
            host_repository=self.hosts,
            trigger_repository=self.triggers,
            event_repository=self.events,
            sender=self.sender,
            audit=self.audit,
            outbox=self.outbox,
        )

    def test_successful_acknowledgement(self):
        result = self.service.acknowledge(
            "1050", "reboot", self.actor
        )

        self.assertTrue(result["success"])
        self.assertTrue(result["trapper_sent"])
        self.events.acknowledge_events.assert_called_once_with(
            ["9001", "9002"]
        )
        self.sender.send_value.assert_called_once_with(
            "1050", "fleet.router.reboot_alert", 0
        )
        self.assertEqual(self.audit.record.call_count, 2)

        self.assertEqual(
            self.outbox.get_event("9001")["status"], "sent"
        )
        self.assertEqual(
            self.outbox.get_event("9002")["status"], "sent"
        )

    def test_rejects_invalid_alert_type(self):
        with self.assertRaises(ValueError):
            self.service.acknowledge(
                "1050", "unknown", self.actor
            )

        self.events.acknowledge_events.assert_not_called()

    def test_rejects_invalid_actor(self):
        with self.assertRaises(ValueError):
            self.service.acknowledge(
                "1050",
                "reboot",
                {"userid": "x", "username": ""},
            )

        self.events.acknowledge_events.assert_not_called()

    def test_missing_host_does_not_write(self):
        self.hosts.get_by_name.return_value = None

        result = self.service.acknowledge(
            "1050", "reboot", self.actor
        )

        self.assertEqual(result["reason"], "vehicle_not_found")
        self.events.acknowledge_events.assert_not_called()
        self.sender.send_value.assert_not_called()

    def test_disabled_host_does_not_write(self):
        self.hosts.get_by_name.return_value["status"] = "1"

        result = self.service.acknowledge(
            "1050", "reboot", self.actor
        )

        self.assertEqual(result["reason"], "vehicle_disabled")
        self.events.acknowledge_events.assert_not_called()

    def test_no_active_problem_does_not_write(self):
        self.events.get_active_problems.return_value = []

        result = self.service.acknowledge(
            "1050", "reboot", self.actor
        )

        self.assertEqual(
            result["reason"], "no_new_active_problem"
        )
        self.events.acknowledge_events.assert_not_called()
        self.sender.send_value.assert_not_called()

    def test_ignores_problem_from_another_trigger(self):
        self.events.get_active_problems.return_value = [
            {"eventid": "8000", "objectid": "999"},
        ]

        result = self.service.acknowledge(
            "1050", "reboot", self.actor
        )

        self.assertEqual(
            result["reason"], "no_new_active_problem"
        )
        self.events.acknowledge_events.assert_not_called()
        self.sender.send_value.assert_not_called()

    def test_partial_ack_moves_all_events_to_manual_review(self):
        self.events.acknowledge_events.return_value = ["9001"]

        result = self.service.acknowledge(
            "1050", "reboot", self.actor
        )

        self.assertFalse(result["success"])
        self.assertEqual(
            result["reason"], "manual_review_required"
        )
        self.assertEqual(
            set(result["manual_review_event_ids"]),
            {"9001", "9002"},
        )
        self.sender.send_value.assert_not_called()

        self.assertEqual(
            self.outbox.get_event("9001")["status"],
            "manual_review",
        )
        self.assertEqual(
            self.outbox.get_event("9002")["status"],
            "manual_review",
        )

    def test_trapper_failure_retry_does_not_repeat_ack(self):
        self.sender.send_value.side_effect = [
            OSError("sender unavailable"),
            None,
        ]

        first = self.service.acknowledge(
            "1050", "reboot", self.actor
        )

        self.assertTrue(first["success"])
        self.assertFalse(first["trapper_sent"])
        self.assertEqual(
            first["reason"], "acknowledged_trapper_failed"
        )
        self.assertEqual(
            self.outbox.get_event("9001")["status"],
            "trapper_pending",
        )

        self.events.get_active_problems.reset_mock()
        self.events.acknowledge_events.reset_mock()

        second = self.service.acknowledge(
            "1050", "reboot", self.actor
        )

        self.assertTrue(second["success"])
        self.assertTrue(second["trapper_sent"])
        self.assertEqual(
            self.outbox.get_event("9001")["status"], "sent"
        )
        self.events.acknowledge_events.assert_not_called()
        self.assertEqual(self.sender.send_value.call_count, 2)

    def test_recovers_ack_from_resolved_event_history(self):
        created_at = time.time() - 5

        self.outbox.prepare_events(
            vehicle_id="1050",
            alert_type="reboot",
            trigger_id="501",
            event_ids=["9001"],
            actor=self.actor,
            created_at=created_at,
        )

        self.events.get_events.return_value = [
            {
                "eventid": "9001",
                "objectid": "501",
                "value": "0",
                "acknowledged": "1",
                "acknowledges": [
                    {
                        "userid": "3",
                        "clock": int(time.time()),
                        "action": "1",
                    }
                ],
            }
        ]
        self.events.get_active_problems.return_value = []

        result = self.service.acknowledge(
            "1050", "reboot", self.actor
        )

        self.events.get_events.assert_called_once_with(
            ["501"], include_resolved=True
        )
        self.events.acknowledge_events.assert_not_called()
        self.sender.send_value.assert_called_once_with(
            "1050", "fleet.router.reboot_alert", 0
        )
        self.assertTrue(result["trapper_sent"])
        self.assertEqual(
            self.outbox.get_event("9001")["status"], "sent"
        )

    def test_ambiguous_ack_moves_to_manual_review(self):
        self.outbox.prepare_events(
            vehicle_id="1050",
            alert_type="reboot",
            trigger_id="501",
            event_ids=["9001"],
            actor=self.actor,
            created_at=time.time() - 5,
        )

        self.events.get_active_problems.return_value = []

        result = self.service.acknowledge(
            "1050", "reboot", self.actor
        )

        self.assertFalse(result["success"])
        self.assertEqual(
            self.outbox.get_event("9001")["status"],
            "manual_review",
        )
        self.events.acknowledge_events.assert_not_called()
        self.sender.send_value.assert_not_called()

    def test_audit_failure_does_not_change_ack_result(self):
        self.audit.record.side_effect = OSError(
            "audit unavailable"
        )

        result = self.service.acknowledge(
            "1050", "reboot", self.actor
        )

        self.assertTrue(result["success"])
        self.assertTrue(result["trapper_sent"])
        self.assertEqual(len(result["audit_errors"]), 2)

    def test_overnight_uses_its_own_trapper_key(self):
        self.triggers.get_fleet_alert_triggers.return_value = {
            ("10648", "overnight"): {"triggerid": "502"},
        }
        self.events.get_active_problems.return_value = [
            {"eventid": "9003", "objectid": "502"},
        ]
        self.events.acknowledge_events.return_value = ["9003"]

        result = self.service.acknowledge(
            "1050", "overnight", self.actor
        )

        self.assertTrue(result["success"])
        self.sender.send_value.assert_called_once_with(
            "1050", "fleet.router.overnight_alert", 0
        )

    def test_existing_sent_event_is_never_acknowledged_again(self):
        self.outbox.prepare_events(
            vehicle_id="1050",
            alert_type="reboot",
            trigger_id="501",
            event_ids=["9001"],
            actor=self.actor,
        )
        self.outbox.set_status(
            "9001", "trapper_pending"
        )
        self.outbox.set_status("9001", "sent")

        self.events.get_active_problems.return_value = [
            {"eventid": "9001", "objectid": "501"},
        ]

        result = self.service.acknowledge(
            "1050", "reboot", self.actor
        )

        self.events.acknowledge_events.assert_not_called()
        self.sender.send_value.assert_not_called()
        self.assertEqual(
            self.outbox.get_event("9001")["status"], "sent"
        )
        self.assertEqual(
            result["reason"], "no_new_active_problem"
        )


if __name__ == "__main__":
    unittest.main()
