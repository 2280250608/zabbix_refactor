# -*- coding: utf-8 -*-
"""
مسئولیت: آزمون واحد HTTP Handler تأیید هشدارهای ناوگان.

وظایف:
- بررسی درخواست موفق ACK با هویت کاربر
- بررسی اعتبارسنجی هویت و ورودی درخواست
- بررسی مسیر و متد HTTP
- بررسی محدودیت اندازه بدنه درخواست
- اطمینان از فراخوانی صحیح سرویس Application

وابستگی‌ها:
- unittest و unittest.mock
- کتابخانه استاندارد HTTP و urllib
- interfaces.http.routes.notifications

محدودیت‌ها:
- سرویس ACK با Mock جایگزین می‌شود.
- هیچ اتصال یا تغییری در Zabbix انجام نمی‌شود.
- هیچ داده‌ای به Trapper ارسال نمی‌شود.
"""

import json
import threading
import unittest
from http.server import ThreadingHTTPServer
from urllib.error import HTTPError
from urllib.request import Request, urlopen
from unittest.mock import Mock
from types import SimpleNamespace

from interfaces.http.routes.notifications import (
    ACK_PATH,
    create_notification_handler,
)


class NotificationHTTPTests(unittest.TestCase):

    def setUp(self):
        self.service = Mock()
        self.service.acknowledge.return_value = {
            "success": True,
            "reason": "acknowledged",
            "acknowledged_event_ids": ["12345"],
            "trapper_sent": True,
            "trapper_error_type": None,
            "manual_review_event_ids": [],
            "audit_errors": [],
        }

        self.report_service = Mock()
        self.report_service.get_status_segment_report.return_value = {
            "mode": "status_segments",
            "rows": [],
            "vehicle_options": [],
        }
        self.report_service.get_failure_trend.return_value = {
            "days": [],
            "generated_at": 1795600000,
            "problem_events": 0,
        }

        self.report_service.get_startup_report.return_value = {
            "rows": [],
            "vehicle_options": [],
            "generated_at": 1795600000,
            "history_days": 7,
            "oldest_available": 1794995200,
        }

        self.alerts_history_service = Mock()
        self.alerts_history_service.get_history.return_value = {
            "rows": [],
            "vehicle_options": [],
            "generated_at": 1795600000,
        }

        handler = create_notification_handler(
            self.service,
            self.report_service,
            alerts_history_service=self.alerts_history_service,
        )
        self.server = ThreadingHTTPServer(("127.0.0.1", 0), handler)
        self.server_thread = threading.Thread(
            target=self.server.serve_forever,
            daemon=True,
        )
        self.server_thread.start()

        self.base_url = "http://127.0.0.1:{}".format(
            self.server.server_address[1]
        )

    def tearDown(self):
        self.server.shutdown()
        self.server.server_close()
        self.server_thread.join(timeout=3)

    def _request(
        self,
        method="POST",
        path=ACK_PATH,
        body=None,
        headers=None,
    ):
        request_headers = dict(headers or {})

        if body is not None:
            if isinstance(body, bytes):
                encoded_body = body
            else:
                encoded_body = json.dumps(body).encode("utf-8")

            request_headers["Content-Type"] = "application/json"
            request_headers["Content-Length"] = str(len(encoded_body))
        else:
            encoded_body = None

        request = Request(
            self.base_url + path,
            data=encoded_body,
            headers=request_headers,
            method=method,
        )

        try:
            response = urlopen(request, timeout=3)
        except HTTPError as error:
            response = error

        with response:
            payload = json.loads(response.read().decode("utf-8"))
            return response.code, payload

    def _valid_headers(self):
        return {
            "X-Zabbix-User-ID": "7",
            "X-Zabbix-Username": "operator",
            "X-Zabbix-User-Name": "%D9%85%D8%AF%DB%8C%D8%B1",
        }

    def _request_with_notification_service(self, notification_service):
        handler = create_notification_handler(
            self.service,
            self.report_service,
            alerts_history_service=self.alerts_history_service,
            notification_service=notification_service,
        )
        server = ThreadingHTTPServer(("127.0.0.1", 0), handler)
        thread = threading.Thread(
            target=server.serve_forever,
            daemon=True,
        )
        thread.start()

        previous_url = self.base_url
        self.base_url = "http://127.0.0.1:{}".format(
            server.server_address[1]
        )

        try:
            return self._request(
                path="/api/notifications/send-vehicle-problems",
                body={"vehicle_id": "1050"},
                headers=self._valid_headers(),
            )
        finally:
            self.base_url = previous_url
            server.shutdown()
            server.server_close()
            thread.join(timeout=3)

    def test_vehicle_notification_service_unavailable_returns_503(self):
        status, payload = self._request(
            path="/api/notifications/send-vehicle-problems",
            body={"vehicle_id": "1050"},
            headers=self._valid_headers(),
        )

        self.assertEqual(status, 503)
        self.assertFalse(payload["success"])
        self.assertEqual(
            payload["reason"],
            "notification_service_unavailable",
        )

    def test_vehicle_notification_success_response(self):
        notification_service = Mock()
        notification_service.send_vehicle_problems.return_value = (
            SimpleNamespace(
                success=True,
                sent=True,
                problem_count=2,
                message_id="message-101",
            )
        )

        status, payload = self._request_with_notification_service(
            notification_service
        )

        self.assertEqual(status, 200)
        self.assertTrue(payload["success"])
        self.assertTrue(payload["sent"])
        self.assertEqual(payload["problem_count"], 2)
        self.assertEqual(payload["message_id"], "message-101")
        self.assertEqual(
            payload["message"],
            "گزارش مشکلات با موفقیت ارسال شد.",
        )
        notification_service.send_vehicle_problems.assert_called_once_with(
            "1050",
            actor={
                "user_id": "7",
                "username": "operator",
                "full_name": "مدیر",
            },
        )

    def test_vehicle_notification_no_problems_response(self):
        notification_service = Mock()
        notification_service.send_vehicle_problems.return_value = (
            SimpleNamespace(
                success=True,
                sent=False,
                problem_count=0,
                message_id=None,
            )
        )

        status, payload = self._request_with_notification_service(
            notification_service
        )

        self.assertEqual(status, 200)
        self.assertTrue(payload["success"])
        self.assertFalse(payload["sent"])
        self.assertEqual(payload["problem_count"], 0)
        self.assertEqual(
            payload["message"],
            "برای این خودرو مشکل فعالی وجود ندارد.",
        )
        self.assertNotIn("message_id", payload)

    def test_vehicle_notification_provider_failure_returns_502(self):
        notification_service = Mock()
        notification_service.send_vehicle_problems.return_value = (
            SimpleNamespace(
                success=False,
                sent=False,
                problem_count=2,
                message_id=None,
            )
        )

        status, payload = self._request_with_notification_service(
            notification_service
        )

        self.assertEqual(status, 502)
        self.assertFalse(payload["success"])
        self.assertEqual(
            payload["error"],
            "Unable to send vehicle notification",
        )

    def test_vehicle_notification_lookup_error_returns_502(self):
        notification_service = Mock()
        notification_service.send_vehicle_problems.side_effect = (
            RuntimeError("Zabbix read failed")
        )

        status, payload = self._request_with_notification_service(
            notification_service
        )

        self.assertEqual(status, 502)
        self.assertFalse(payload["success"])
        self.assertEqual(
            payload["error"],
            "Unable to send vehicle notification",
        )
        self.assertNotIn("Zabbix read failed", str(payload))


    def test_successful_health_history_get(self):
        expected = {
            "range": "7d",
            "generated_at": 1795600000,
            "labels": [],
            "fleet": {
                "healthy": [],
                "problem": [],
                "unknown": [],
            },
            "vehicle": {
                "id": "1050",
                "name": "Vehicle 1050",
                "points": [],
            },
            "truncated": False,
            "vehicle_count": 1,
        }
        self.report_service.get_health_history.return_value = expected

        status, payload = self._request(
            method="GET",
            path="/api/history?range=7d&vehicle_id=1050",
        )

        self.assertEqual(status, 200)
        self.assertEqual(payload, expected)
        self.report_service.get_health_history.assert_called_once_with(
            "7d", "1050"
        )

    def test_health_history_rejects_duplicate_parameter(self):
        status, payload = self._request(
            method="GET",
            path="/api/history?range=7d&range=30d",
        )

        self.assertEqual(status, 400)
        self.assertEqual(
            payload["reason"],
            "duplicate_health_history_parameter",
        )
        self.report_service.get_health_history.assert_not_called()

    def test_health_history_rejects_invalid_vehicle_id(self):
        status, payload = self._request(
            method="GET",
            path="/api/history?vehicle_id=abc",
        )

        self.assertEqual(status, 400)
        self.assertEqual(payload["reason"], "invalid_vehicle_id")
        self.report_service.get_health_history.assert_not_called()

    def test_health_history_service_exception_is_sanitized(self):
        self.report_service.get_health_history.side_effect = RuntimeError(
            "internal detail"
        )

        status, payload = self._request(
            method="GET",
            path="/api/history",
        )

        self.assertEqual(status, 500)
        self.assertEqual(payload["reason"], "internal_error")
        self.assertEqual(payload["error_type"], "RuntimeError")
        self.assertNotIn("internal detail", str(payload))

    def test_successful_report_get(self):
        status, payload = self._request(
            method="GET",
            path=(
                "/api/report?vehicle_id=1050"
                "&from=2026-11-24&to=2026-11-24"
                "&equipment=nvr&status=problem"
            ),
        )

        self.assertEqual(status, 200)
        self.assertEqual(payload["mode"], "status_segments")
        self.report_service.get_status_segment_report.assert_called_once_with({
            "vehicle_id": "1050",
            "from": "2026-11-24",
            "to": "2026-11-24",
            "equipment": "nvr",
            "status": "problem",
        })

    def test_successful_failure_trend_get(self):
        status, payload = self._request(
            method="GET",
            path="/api/failure-trend",
        )

        self.assertEqual(status, 200)
        self.assertEqual(payload["days"], [])
        self.report_service.get_failure_trend.assert_called_once_with()

    def test_failure_trend_rejects_query_parameters(self):
        status, payload = self._request(
            method="GET",
            path="/api/failure-trend?vehicle_id=1050",
        )

        self.assertEqual(status, 400)
        self.assertEqual(
            payload["reason"],
            "failure_trend_query_not_supported",
        )
        self.report_service.get_failure_trend.assert_not_called()

    def test_failure_trend_service_exception_is_sanitized(self):
        self.report_service.get_failure_trend.side_effect = RuntimeError(
            "internal trend detail"
        )

        status, payload = self._request(
            method="GET",
            path="/api/failure-trend",
        )

        self.assertEqual(status, 500)
        self.assertEqual(payload["reason"], "internal_error")
        self.assertEqual(payload["error_type"], "RuntimeError")
        self.assertNotIn("internal trend detail", json.dumps(payload))

    def test_report_rejects_unknown_query_parameter(self):
        status, payload = self._request(
            method="GET",
            path="/api/report?vehicle_id=1050&unexpected=value",
        )

        self.assertEqual(status, 400)
        self.assertEqual(payload["reason"], "invalid_report_parameters")
        self.report_service.get_status_segment_report.assert_not_called()

    def test_report_rejects_duplicate_query_parameter(self):
        status, payload = self._request(
            method="GET",
            path="/api/report?vehicle_id=1050&vehicle_id=1051",
        )

        self.assertEqual(status, 400)
        self.assertEqual(payload["reason"], "duplicate_report_parameter")
        self.report_service.get_status_segment_report.assert_not_called()

    def test_report_service_exception_is_sanitized(self):
        self.report_service.get_status_segment_report.side_effect = RuntimeError(
            "internal report detail"
        )

        status, payload = self._request(
            method="GET",
            path="/api/report?vehicle_id=1050",
        )

        self.assertEqual(status, 500)
        self.assertEqual(payload["reason"], "internal_error")
        self.assertEqual(payload["error_type"], "RuntimeError")
        self.assertNotIn("internal report detail", json.dumps(payload))

    def test_successful_alerts_history_get(self):
        status, payload = self._request(
            method="GET",
            path="/api/alerts/history?vehicle_id=1050&alert_type=reboot",
        )

        self.assertEqual(status, 200)
        self.assertEqual(payload["rows"], [])
        self.assertEqual(payload["generated_at"], 1795600000)
        self.alerts_history_service.get_history.assert_called_once_with({
            "vehicle_id": "1050",
            "alert_type": "reboot",
        })

    def test_alerts_history_rejects_unknown_query_parameter(self):
        status, payload = self._request(
            method="GET",
            path="/api/alerts/history?unexpected=value",
        )

        self.assertEqual(status, 400)
        self.assertEqual(
            payload["reason"],
            "invalid_alert_history_parameters",
        )
        self.alerts_history_service.get_history.assert_not_called()

    def test_alerts_history_rejects_duplicate_query_parameter(self):
        status, payload = self._request(
            method="GET",
            path="/api/alerts/history?vehicle_id=1050&vehicle_id=1051",
        )

        self.assertEqual(status, 400)
        self.assertEqual(
            payload["reason"],
            "duplicate_alert_history_parameter",
        )
        self.alerts_history_service.get_history.assert_not_called()

    def test_alerts_history_invalid_service_parameters_return_400(self):
        self.alerts_history_service.get_history.side_effect = ValueError(
            "invalid date"
        )

        status, payload = self._request(
            method="GET",
            path="/api/alerts/history?from=invalid-date",
        )

        self.assertEqual(status, 400)
        self.assertEqual(
            payload["reason"],
            "invalid_alert_history_parameters",
        )

    def test_alerts_history_service_exception_is_sanitized(self):
        self.alerts_history_service.get_history.side_effect = RuntimeError(
            "internal history detail"
        )

        status, payload = self._request(
            method="GET",
            path="/api/alerts/history",
        )

        self.assertEqual(status, 500)
        self.assertEqual(payload["reason"], "internal_error")
        self.assertEqual(payload["error_type"], "RuntimeError")
        self.assertNotIn("internal history detail", json.dumps(payload))

    def test_alerts_history_rejects_non_dict_service_response(self):
        self.alerts_history_service.get_history.return_value = []

        status, payload = self._request(
            method="GET",
            path="/api/alerts/history",
        )

        self.assertEqual(status, 500)
        self.assertEqual(payload["reason"], "invalid_service_response")

    def test_successful_acknowledgement(self):
        status, payload = self._request(
            body={
                "vehicle_id": "1050",
                "alert_type": "reboot",
            },
            headers=self._valid_headers(),
        )

        self.assertEqual(status, 200)
        self.assertTrue(payload["success"])

        self.service.acknowledge.assert_called_once_with(
            vehicle_id="1050",
            alert_type="reboot",
            acknowledged_by={
                "userid": "7",
                "username": "operator",
                "name": "مدیر",
            },
        )

    def test_missing_user_identity_is_rejected(self):
        status, payload = self._request(
            body={"vehicle_id": "1050"},
        )

        self.assertEqual(status, 401)
        self.assertEqual(payload["reason"], "invalid_user_identity")
        self.service.acknowledge.assert_not_called()

    def test_invalid_vehicle_id_is_rejected(self):
        status, payload = self._request(
            body={"vehicle_id": "../1050"},
            headers=self._valid_headers(),
        )

        self.assertEqual(status, 400)
        self.assertEqual(payload["reason"], "invalid_vehicle_id")
        self.service.acknowledge.assert_not_called()

    def test_invalid_alert_type_is_rejected(self):
        status, payload = self._request(
            body={
                "vehicle_id": "1050",
                "alert_type": "unknown",
            },
            headers=self._valid_headers(),
        )

        self.assertEqual(status, 400)
        self.assertEqual(payload["reason"], "invalid_alert_type")
        self.service.acknowledge.assert_not_called()

    def test_invalid_json_is_rejected(self):
        status, payload = self._request(
            body=b"{invalid-json",
            headers=self._valid_headers(),
        )

        self.assertEqual(status, 400)
        self.assertEqual(payload["reason"], "invalid_json")
        self.service.acknowledge.assert_not_called()

    def test_unknown_path_is_rejected(self):
        status, payload = self._request(
            path="/api/unknown",
            body={"vehicle_id": "1050"},
            headers=self._valid_headers(),
        )

        self.assertEqual(status, 404)
        self.assertEqual(payload["reason"], "not_found")
        self.service.acknowledge.assert_not_called()

    def test_get_method_is_rejected(self):
        status, payload = self._request(method="GET")

        self.assertEqual(status, 405)
        self.assertEqual(payload["reason"], "method_not_allowed")
        self.service.acknowledge.assert_not_called()

    def test_oversized_body_is_rejected(self):
        status, payload = self._request(
            body=b"x" * 4097,
            headers=self._valid_headers(),
        )

        self.assertEqual(status, 413)
        self.assertEqual(
            payload["reason"],
            "request_body_size_invalid",
        )
        self.service.acknowledge.assert_not_called()

    def test_service_exception_returns_sanitized_error(self):
        self.service.acknowledge.side_effect = RuntimeError(
            "internal test detail"
        )

        status, payload = self._request(
            body={"vehicle_id": "1050"},
            headers=self._valid_headers(),
        )

        self.assertEqual(status, 500)
        self.assertEqual(payload["reason"], "internal_error")
        self.assertEqual(payload["error_type"], "RuntimeError")
        self.assertNotIn("internal test detail", json.dumps(payload))

    def test_non_object_json_is_rejected(self):
        status, payload = self._request(
            body=["1050"],
            headers=self._valid_headers(),
        )

        self.assertEqual(status, 400)
        self.assertEqual(payload["reason"], "invalid_request")
        self.service.acknowledge.assert_not_called()


    def test_successful_startup_report_get(self):
        status, payload = self._request(
            method="GET",
            path="/api/startup-report?vehicle_id=1050&from=1795600000",
        )
        self.assertEqual(status, 200)
        self.assertEqual(payload["history_days"], 7)
        self.report_service.get_startup_report.assert_called_once_with({
            "vehicle_id": "1050", "from": "1795600000",
        })

    def test_startup_report_rejects_unknown_parameter(self):
        status, payload = self._request(
            method="GET", path="/api/startup-report?unexpected=1",
        )
        self.assertEqual(status, 400)
        self.assertEqual(payload["reason"], "invalid_startup_report_parameters")
        self.report_service.get_startup_report.assert_not_called()

    def test_startup_report_rejects_duplicate_parameter(self):
        status, payload = self._request(
            method="GET",
            path="/api/startup-report?vehicle_id=1050&vehicle_id=1051",
        )
        self.assertEqual(status, 400)
        self.assertEqual(payload["reason"], "duplicate_startup_report_parameter")
        self.report_service.get_startup_report.assert_not_called()

    def test_startup_report_invalid_parameters_return_400(self):
        self.report_service.get_startup_report.side_effect = ValueError(
            "private detail"
        )
        status, payload = self._request(
            method="GET", path="/api/startup-report?from=bad-date",
        )
        self.assertEqual(status, 400)
        self.assertEqual(payload["reason"], "invalid_startup_report_parameters")
        self.assertNotIn("private detail", json.dumps(payload))

    def test_startup_report_exception_is_sanitized(self):
        self.report_service.get_startup_report.side_effect = RuntimeError(
            "internal startup detail"
        )
        status, payload = self._request(
            method="GET", path="/api/startup-report",
        )
        self.assertEqual(status, 500)
        self.assertEqual(payload["reason"], "internal_error")
        self.assertEqual(payload["error_type"], "RuntimeError")
        self.assertNotIn("internal startup detail", json.dumps(payload))

    def test_startup_report_rejects_non_dict_response(self):
        self.report_service.get_startup_report.return_value = []
        status, payload = self._request(
            method="GET", path="/api/startup-report",
        )
        self.assertEqual(status, 500)
        self.assertEqual(payload["reason"], "invalid_service_response")


if __name__ == "__main__":
    unittest.main()
