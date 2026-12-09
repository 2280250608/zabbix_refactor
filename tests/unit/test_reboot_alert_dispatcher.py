# -*- coding: utf-8 -*-
"""
مسئولیت: آزمون مستقل Dispatcher اعلان‌های Reboot و Overnight.
وظایف: بررسی رزرو، ارسال، شکست، تلاش مجدد و حفظ وضعیت.
وابستگی‌ها: unittest و Fakeهای محلی.
محدودیت: هیچ درخواست واقعی به Zabbix یا سرویس پیام‌رسان ارسال نمی‌شود.
"""

import copy
import unittest

from application.notifications.models import NotificationResult
from application.notifications.reboot_dispatcher import (
    RebootAlertNotificationDispatcher,
)


class FakeStateRepository:
    def __init__(self, records):
        self.state = {"vehicles": copy.deepcopy(records)}

    def get_all(self):
        return copy.deepcopy(self.state)

    def update_vehicle(self, vehicle_id, updater):
        current = self.state["vehicles"].get(str(vehicle_id), {})
        updated = updater(copy.deepcopy(current))
        self.state["vehicles"][str(vehicle_id)] = copy.deepcopy(updated)
        return copy.deepcopy(updated)


class FakeNotificationService:
    def __init__(self, results=None, exception=None):
        self.results = list(results or [])
        self.exception = exception
        self.requests = []

    def send(self, request):
        self.requests.append(request)
        if self.exception:
            raise self.exception
        if self.results:
            return self.results.pop(0)
        return NotificationResult(
            success=True,
            sent=True,
            problem_count=0,
            provider="fake",
        )


def make_record(alerts=None):
    return {
        "last_reboot_alert_boot": None,
        "last_overnight_alert_boot": None,
        "pending_alerts": copy.deepcopy(alerts or {}),
        "custom_field": "preserve",
    }


def pending_alert(boot=1000, detected=1100, **extra):
    result = {
        "boot_timestamp": boot,
        "detected_at": detected,
    }
    result.update(extra)
    return result


class RebootAlertNotificationDispatcherTests(unittest.TestCase):

    def make_dispatcher(self, record, service=None, now=1200):
        state = FakeStateRepository({"1050": record})
        notifications = service or FakeNotificationService()
        dispatcher = RebootAlertNotificationDispatcher(
            state_repository=state,
            notification_service=notifications,
            clock=lambda: now,
            lease_seconds=300,
        )
        return dispatcher, state, notifications

    def test_success_sends_and_removes_pending(self):
        dispatcher, state, notifications = self.make_dispatcher(
            make_record({"reboot": pending_alert()})
        )

        result = dispatcher.dispatch_pending()
        record = state.get_all()["vehicles"]["1050"]

        self.assertEqual(result["sent"], 1)
        self.assertEqual(len(notifications.requests), 1)
        self.assertEqual(notifications.requests[0].notification_type, "reboot")
        self.assertEqual(
            notifications.requests[0].notification_id,
            "reboot-1050-1000",
        )
        self.assertEqual(record["last_reboot_alert_boot"], 1000)
        self.assertNotIn("reboot", record["pending_alerts"])
        self.assertEqual(record["custom_field"], "preserve")

    def test_failed_send_keeps_pending_for_retry(self):
        failed = NotificationResult(
            success=False,
            sent=False,
            problem_count=0,
            provider="fake",
            error_type="ProviderError",
        )
        dispatcher, state, _ = self.make_dispatcher(
            make_record({"reboot": pending_alert()}),
            service=FakeNotificationService(results=[failed]),
        )

        result = dispatcher.dispatch_pending()
        record = state.get_all()["vehicles"]["1050"]

        self.assertEqual(result["failed"], 1)
        self.assertEqual(record["pending_alerts"]["reboot"]["status"], "pending")
        self.assertNotIn("last_reboot_alert_boot", {
            key: value for key, value in record.items()
            if key == "last_reboot_alert_boot" and value is not None
        })

    def test_active_lease_prevents_duplicate_send(self):
        dispatcher, _, notifications = self.make_dispatcher(
            make_record({
                "reboot": pending_alert(
                    status="sending",
                    sending_at=1150,
                    attempts=1,
                )
            }),
            now=1200,
        )

        result = dispatcher.dispatch_pending()

        self.assertEqual(result["skipped"], 1)
        self.assertEqual(notifications.requests, [])

    def test_expired_lease_can_be_retried(self):
        dispatcher, state, notifications = self.make_dispatcher(
            make_record({
                "overnight": pending_alert(
                    status="sending",
                    sending_at=800,
                    attempts=1,
                )
            }),
            now=1200,
        )

        result = dispatcher.dispatch_pending()

        self.assertEqual(result["sent"], 1)
        self.assertEqual(len(notifications.requests), 1)
        record = state.get_all()["vehicles"]["1050"]
        self.assertEqual(record["last_overnight_alert_boot"], 1000)
        self.assertNotIn("overnight", record["pending_alerts"])

    def test_other_pending_alert_is_preserved(self):
        dispatcher, state, _ = self.make_dispatcher(
            make_record({
                "reboot": pending_alert(1000, 1100),
                "overnight": pending_alert(900, 1000),
            })
        )

        result = dispatcher.dispatch_pending()
        record = state.get_all()["vehicles"]["1050"]

        self.assertEqual(result["sent"], 2)
        self.assertEqual(record["last_reboot_alert_boot"], 1000)
        self.assertEqual(record["last_overnight_alert_boot"], 900)
        self.assertEqual(record["pending_alerts"], {})

    def test_provider_exception_releases_pending(self):
        dispatcher, state, _ = self.make_dispatcher(
            make_record({"reboot": pending_alert()}),
            service=FakeNotificationService(
                exception=RuntimeError("fake failure")
            ),
        )

        result = dispatcher.dispatch_pending()
        record = state.get_all()["vehicles"]["1050"]

        self.assertEqual(result["failed"], 1)
        self.assertEqual(record["pending_alerts"]["reboot"]["status"], "pending")
        self.assertEqual(
            record["pending_alerts"]["reboot"]["last_error_type"],
            "RuntimeError",
        )


if __name__ == "__main__":
    unittest.main()
