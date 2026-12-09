# -*- coding: utf-8 -*-
"""
مسئولیت: آزمون Repository صف پایدار تأیید هشدارها.
وظایف:
- بررسی ثبت و بازیابی Eventها
- بررسی یکتایی و جلوگیری از بازنشانی وضعیت
- بررسی انتقال مجاز و غیرمجاز وضعیت‌ها
- بررسی اعتبارسنجی داده‌ها و عملیات هم‌زمان
وابستگی‌ها: unittest، tempfile و AcknowledgementOutboxRepository.
محدودیت: هیچ درخواست واقعی به Zabbix یا Trapper ارسال نمی‌شود.
"""

import tempfile
import unittest
from pathlib import Path

from infrastructure.persistence.acknowledgement_outbox_repository import (
    AcknowledgementOutboxRepository,
)
from infrastructure.persistence.json_store import PersistenceError


class AcknowledgementOutboxRepositoryTests(unittest.TestCase):

    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp_dir.cleanup)

        self.repository = AcknowledgementOutboxRepository(
            path=str(Path(self.temp_dir.name) / "outbox.json")
        )

        self.actor = {
            "userid": "3",
            "username": "operator",
            "name": "Fleet Operator",
        }

    def prepare(self, event_ids=None, actor=None):
        return self.repository.prepare_events(
            vehicle_id="1050",
            alert_type="reboot",
            trigger_id="501",
            event_ids=event_ids or ["9001", "9002"],
            actor=actor or self.actor,
        )

    def test_initial_state_is_empty(self):
        state = self.repository.get_all()

        self.assertEqual(state["version"], 1)
        self.assertEqual(state["events"], {})
        self.assertEqual(self.repository.get_pending_events(), [])

    def test_prepare_events_creates_ack_pending_records(self):
        records = self.prepare()

        self.assertEqual(len(records), 2)
        self.assertEqual(
            {record["status"] for record in records},
            {"ack_pending"},
        )
        self.assertEqual(
            self.repository.get_event("9001")["actor"],
            self.actor,
        )

    def test_prepare_is_idempotent_for_same_operation(self):
        first = self.prepare()
        self.repository.set_status("9001", "trapper_pending")
        self.repository.set_status("9001", "sent")

        second = self.prepare()

        self.assertEqual(len(first), 2)
        self.assertEqual(len(second), 2)
        self.assertEqual(
            self.repository.get_event("9001")["status"],
            "sent",
        )

    def test_event_cannot_be_reused_by_another_operation(self):
        self.prepare()

        with self.assertRaises(PersistenceError):
            self.repository.prepare_events(
                vehicle_id="1050",
                alert_type="overnight",
                trigger_id="502",
                event_ids=["9001"],
                actor=self.actor,
            )

    def test_event_cannot_be_reused_by_another_actor(self):
        self.prepare()

        another_actor = {
            "userid": "4",
            "username": "another",
            "name": "Another Operator",
        }

        with self.assertRaises(PersistenceError):
            self.prepare(event_ids=["9001"], actor=another_actor)

    def test_allowed_status_transitions(self):
        self.prepare(event_ids=["9001"])

        self.repository.set_status("9001", "trapper_pending")
        self.assertEqual(
            self.repository.get_event("9001")["status"],
            "trapper_pending",
        )

        self.repository.set_status("9001", "sent")
        self.assertEqual(
            self.repository.get_event("9001")["status"],
            "sent",
        )

    def test_sent_status_cannot_be_reverted(self):
        self.prepare(event_ids=["9001"])
        self.repository.set_status("9001", "trapper_pending")
        self.repository.set_status("9001", "sent")

        with self.assertRaises(PersistenceError):
            self.repository.set_status("9001", "trapper_pending")

        self.assertEqual(
            self.repository.get_event("9001")["status"],
            "sent",
        )

    def test_manual_review_is_terminal(self):
        self.prepare(event_ids=["9001"])
        self.repository.set_status("9001", "manual_review")

        with self.assertRaises(PersistenceError):
            self.repository.set_status("9001", "ack_pending")

        self.assertEqual(
            self.repository.get_event("9001")["status"],
            "manual_review",
        )

    def test_pending_events_excludes_sent_and_manual_review(self):
        self.prepare()

        self.repository.set_status("9001", "trapper_pending")
        self.repository.set_status("9002", "manual_review")

        pending = self.repository.get_pending_events()

        self.assertEqual(
            [record["event_id"] for record in pending],
            ["9001"],
        )

    def test_invalid_event_and_vehicle_ids_are_rejected(self):
        with self.assertRaises(ValueError):
            self.repository.get_event("invalid")

        with self.assertRaises(ValueError):
            self.repository.prepare_events(
                vehicle_id="vehicle",
                alert_type="reboot",
                trigger_id="501",
                event_ids=["9001"],
                actor=self.actor,
            )

    def test_invalid_actor_is_rejected(self):
        with self.assertRaises(ValueError):
            self.prepare(actor={"userid": "x", "username": ""})

    def test_unknown_event_status_is_rejected(self):
        self.prepare(event_ids=["9001"])

        with self.assertRaises(ValueError):
            self.repository.set_status("9001", "unknown")

    def test_missing_event_status_update_is_rejected(self):
        with self.assertRaises(KeyError):
            self.repository.set_status("9999", "sent")

    def test_invalid_persisted_state_is_rejected(self):
        self.repository.store.write({
            "version": 1,
            "events": {
                "9001": {
                    "event_id": "9001",
                    "status": "invalid",
                }
            },
        })

        with self.assertRaises(PersistenceError):
            self.repository.get_all()


if __name__ == "__main__":
    unittest.main()
