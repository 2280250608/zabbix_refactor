# -*- coding: utf-8 -*-
"""
مسئولیت: آزمون یکپارچگی Dispatcher با Repository واقعی وضعیت هشدار.
وظایف: بررسی ذخیره اتمیک، تکمیل ارسال و حفظ Pending پس از شکست.
وابستگی‌ها: unittest و فایل موقت سیستم.
محدودیت: فقط فایل موقت ساخته می‌شود؛ هیچ پیام واقعی ارسال نمی‌شود.
"""

import os
import tempfile
import unittest

from application.notifications.models import NotificationResult
from application.notifications.reboot_dispatcher import (
    RebootAlertNotificationDispatcher,
)
from infrastructure.persistence.reboot_alert_state_repository import (
    RebootAlertStateRepository,
)


class FakeNotificationService:
    def __init__(self, success=True):
        self.success = success
        self.requests = []

    def send(self, request):
        self.requests.append(request)
        return NotificationResult(
            success=self.success,
            sent=self.success,
            problem_count=0,
            provider="fake",
            error_type=None if self.success else "FakeFailure",
        )


class RebootAlertDispatcherPersistenceTests(unittest.TestCase):

    def setUp(self):
        handle, self.path = tempfile.mkstemp(prefix="fleet-reboot-test-")
        os.close(handle)
        os.unlink(self.path)

        self.repository = RebootAlertStateRepository(path=self.path)
        self.repository.save_vehicle("1050", {
            "last_reboot_alert_boot": None,
            "last_overnight_alert_boot": None,
            "pending_alerts": {
                "reboot": {
                    "boot_timestamp": 1000,
                    "detected_at": 1100,
                }
            },
            "custom_field": "preserve",
        })

    def tearDown(self):
        if os.path.exists(self.path):
            os.unlink(self.path)

    def make_dispatcher(self, notification_service):
        return RebootAlertNotificationDispatcher(
            state_repository=self.repository,
            notification_service=notification_service,
            clock=lambda: 1200,
            lease_seconds=300,
        )

    def test_success_is_persisted_atomically(self):
        service = FakeNotificationService(success=True)
        dispatcher = self.make_dispatcher(service)

        result = dispatcher.dispatch_pending()
        record = self.repository.get_vehicle("1050")

        self.assertEqual(result["sent"], 1)
        self.assertEqual(record["last_reboot_alert_boot"], 1000)
        self.assertNotIn("reboot", record["pending_alerts"])
        self.assertEqual(record["custom_field"], "preserve")

        reopened = RebootAlertStateRepository(path=self.path)
        persisted = reopened.get_vehicle("1050")
        self.assertEqual(persisted["last_reboot_alert_boot"], 1000)
        self.assertNotIn("reboot", persisted["pending_alerts"])

    def test_failure_remains_pending_after_reopen(self):
        service = FakeNotificationService(success=False)
        dispatcher = self.make_dispatcher(service)

        result = dispatcher.dispatch_pending()
        reopened = RebootAlertStateRepository(path=self.path)
        record = reopened.get_vehicle("1050")

        self.assertEqual(result["failed"], 1)
        self.assertEqual(record["pending_alerts"]["reboot"]["status"], "pending")
        self.assertIsNone(record["last_reboot_alert_boot"])

    def test_invalid_vehicle_record_is_not_modified(self):
        self.repository.save_vehicle("1002", {
            "pending_alerts": "invalid",
            "custom_field": "untouched",
        })

        service = FakeNotificationService()
        dispatcher = self.make_dispatcher(service)

        dispatcher.dispatch_pending()

        record = self.repository.get_vehicle("1002")
        self.assertEqual(record["pending_alerts"], "invalid")
        self.assertEqual(record["custom_field"], "untouched")


if __name__ == "__main__":
    unittest.main()
