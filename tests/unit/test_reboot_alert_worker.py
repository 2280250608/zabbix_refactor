# -*- coding: utf-8 -*-
"""
مسئولیت: آزمون واحد RebootAlertWorker.

وظایف:
- بررسی اجرای یک چرخه و بازگرداندن نتیجه
- بررسی ادامه Worker پس از خطای یک چرخه
- بررسی توقف کنترل‌شده
- بررسی اعتبارسنجی فاصله اجرا و خروجی سرویس

وابستگی‌ها:
- unittest
- workers.events.event_handler.RebootAlertWorker

محدودیت‌ها:
- هیچ اتصال واقعی به Zabbix برقرار نمی‌شود.
- هیچ فایل وضعیت واقعی خوانده یا نوشته نمی‌شود.
- هیچ اعلان یا Event تأیید نمی‌شود.
"""

import unittest

from workers.events.event_handler import RebootAlertWorker


class FakeStopEvent:
    """جایگزین قطعی Event برای آزمون بدون انتظار واقعی."""

    def __init__(self, stop_after_wait=1):
        self.stopped = False
        self.wait_count = 0
        self.stop_after_wait = stop_after_wait

    def is_set(self):
        return self.stopped

    def wait(self, timeout):
        self.wait_count += 1
        if self.wait_count >= self.stop_after_wait:
            self.stopped = True
            return True
        return False

    def set(self):
        self.stopped = True


class FakeService:
    """سرویس آزمایشی با امکان تعریف نتیجه و خطا."""

    def __init__(self, responses=None):
        self.responses = list(responses or [])
        self.calls = 0

    def run_once(self):
        self.calls += 1

        if not self.responses:
            return {
                "vehicle_count": 0,
                "detected_count": 0,
                "pending_count": 0,
                "active_problem_count": 0,
                "vehicles": [],
            }

        response = self.responses.pop(0)

        if isinstance(response, Exception):
            raise response

        return response


class RebootAlertWorkerTests(unittest.TestCase):

    def test_run_once_returns_service_result(self):
        expected = {
            "vehicle_count": 5,
            "detected_count": 1,
            "pending_count": 1,
            "active_problem_count": 0,
            "vehicles": [],
        }
        service = FakeService([expected])
        worker = RebootAlertWorker(service=service)

        result = worker.run_once()

        self.assertEqual(result, expected)
        self.assertEqual(service.calls, 1)

    def test_run_once_rejects_non_dictionary_result(self):
        service = FakeService(["invalid"])
        worker = RebootAlertWorker(service=service)

        with self.assertRaises(TypeError):
            worker.run_once()

    def test_worker_continues_after_cycle_failure(self):
        service = FakeService([
            RuntimeError("temporary failure"),
            {
                "vehicle_count": 2,
                "detected_count": 0,
                "pending_count": 0,
                "active_problem_count": 0,
                "vehicles": [],
            },
        ])
        stop_event = FakeStopEvent(stop_after_wait=2)

        worker = RebootAlertWorker(
            service=service,
            interval_seconds=30,
            stop_event=stop_event,
        )

        worker.run_forever()

        self.assertEqual(service.calls, 2)
        self.assertEqual(stop_event.wait_count, 2)
        self.assertTrue(stop_event.is_set())

    def test_worker_stops_when_stop_event_is_set(self):
        service = FakeService()
        stop_event = FakeStopEvent()

        worker = RebootAlertWorker(
            service=service,
            stop_event=stop_event,
        )

        worker.stop()
        worker.run_forever()

        self.assertEqual(service.calls, 0)
        self.assertTrue(stop_event.is_set())

    def test_stop_sets_stop_event(self):
        service = FakeService()
        stop_event = FakeStopEvent()
        worker = RebootAlertWorker(
            service=service,
            stop_event=stop_event,
        )

        worker.stop()

        self.assertTrue(stop_event.is_set())

    def test_invalid_interval_is_rejected(self):
        for interval in (0, -1, True, "30", None):
            with self.subTest(interval=interval):
                with self.assertRaises((TypeError, ValueError)):
                    RebootAlertWorker(
                        service=FakeService(),
                        interval_seconds=interval,
                    )


if __name__ == "__main__":
    unittest.main()
