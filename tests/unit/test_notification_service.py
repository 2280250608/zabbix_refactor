"""
مسئولیت: آزمون واحد چرخه ارسال اعلان و ثبت Audit.

وابستگی‌ها: unittest و اجزای داخلی پروژه.
محدودیت: هیچ درخواست شبکه یا تغییر واقعی در Zabbix انجام نمی‌شود.
"""

import tempfile
import unittest
from pathlib import Path

from application.notifications.models import NotificationRequest
from application.notifications.service import NotificationService
from infrastructure.notifications.audit import NotificationAudit
from infrastructure.persistence.audit_repository import AuditRepository


class FakeProvider:
    name = "fake"

    def __init__(self, message_id="101", error=None):
        self.message_id = message_id
        self.error = error
        self.calls = []

    def send_message(self, message):
        self.calls.append(message)
        if self.error:
            raise self.error
        return self.message_id


class FakeAudit:
    def __init__(self, error=None):
        self.records = []
        self.error = error

    def record(self, **kwargs):
        if self.error:
            raise self.error
        self.records.append(kwargs)


class NotificationServiceTests(unittest.TestCase):

    def test_successful_send(self):
        provider = FakeProvider()
        audit = FakeAudit()
        service = NotificationService(provider, audit)

        request = NotificationRequest("1050", "problem message", 2)
        result = service.send(request)

        self.assertTrue(result.success)
        self.assertTrue(result.sent)
        self.assertEqual(result.message_id, "101")
        self.assertEqual(provider.calls, ["problem message"])
        self.assertEqual(audit.records[0]["status"], "success")

    def test_zero_problems_does_not_send(self):
        provider = FakeProvider()
        audit = FakeAudit()
        service = NotificationService(provider, audit)

        request = NotificationRequest("1050", "no problems", 0)
        result = service.send(request)

        self.assertTrue(result.success)
        self.assertFalse(result.sent)
        self.assertEqual(provider.calls, [])
        self.assertEqual(audit.records[0]["sent"], False)

    def test_provider_error_returns_failure(self):
        provider = FakeProvider(error=RuntimeError("provider failure"))
        audit = FakeAudit()
        service = NotificationService(provider, audit)

        request = NotificationRequest("1050", "problem message", 1)
        result = service.send(request)

        self.assertFalse(result.success)
        self.assertFalse(result.sent)
        self.assertEqual(result.error_type, "RuntimeError")
        self.assertEqual(audit.records[0]["status"], "failed")

    def test_audit_error_does_not_change_send_result(self):
        provider = FakeProvider()
        audit = FakeAudit(error=OSError("audit unavailable"))
        service = NotificationService(provider, audit)

        request = NotificationRequest("1050", "problem message", 1)
        result = service.send(request)

        self.assertTrue(result.success)
        self.assertTrue(result.sent)

    def test_invalid_request_type_is_rejected(self):
        service = NotificationService(FakeProvider())

        with self.assertRaises(TypeError):
            service.send({"vehicle_id": "1050"})

    def test_notification_audit_uses_existing_repository(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "notifications.jsonl"
            repository = AuditRepository(path)
            audit = NotificationAudit(repository)

            audit.record(
                vehicle_id="1050",
                provider="bale",
                problem_count=2,
                status="success",
                sent=True,
                actor={
                    "user_id": "3",
                    "username": "operator",
                    "full_name": "Fleet Operator",
                },
            )

            records = repository.list_records()
            self.assertEqual(len(records), 1)
            self.assertEqual(records[0]["action"], "notification_send")
            self.assertEqual(records[0]["vehicle_id"], "1050")
            self.assertEqual(records[0]["username"], "operator")

    def test_notification_audit_does_not_store_sensitive_fields(self):
        with tempfile.TemporaryDirectory() as directory:
            repository = AuditRepository(
                Path(directory) / "notifications.jsonl"
            )
            audit = NotificationAudit(repository)

            audit.record(
                vehicle_id="1050",
                provider="bale",
                problem_count=1,
                status="success",
                sent=True,
                actor={
                    "user_id": "3",
                    "username": "operator",
                    "token": "must-not-be-stored",
                },
            )

            records = repository.list_records()
            self.assertEqual(len(records), 1)
            self.assertNotIn("token", records[0])
            self.assertNotIn("must-not-be-stored", str(records[0]))


    def test_alert_notification_metadata_is_audited(self):
        provider = FakeProvider()
        audit = FakeAudit()
        service = NotificationService(provider, audit)

        request = NotificationRequest(
            "1050",
            "reboot alert",
            1,
            notification_type="reboot",
            notification_id="reboot-1050-1795500000",
        )
        result = service.send(request)

        self.assertTrue(result.success)
        self.assertTrue(result.sent)
        self.assertEqual(
            audit.records[0]["notification_type"], "reboot"
        )
        self.assertEqual(
            audit.records[0]["notification_id"],
            "reboot-1050-1795500000",
        )


    def test_reboot_alert_is_sent_with_zero_problem_count(self):
        provider = FakeProvider()
        service = NotificationService(provider)

        request = NotificationRequest(
            "1050",
            "reboot alert",
            0,
            notification_type="reboot",
            notification_id="reboot-1050-1795500000",
        )
        result = service.send(request)

        self.assertTrue(result.success)
        self.assertTrue(result.sent)
        self.assertEqual(result.problem_count, 0)
        self.assertEqual(provider.calls, ["reboot alert"])


if __name__ == "__main__":
    unittest.main()
