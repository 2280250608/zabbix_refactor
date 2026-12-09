# -*- coding: utf-8 -*-
"""
مسئولیت: دریافت و اعتبارسنجی درخواست‌های HTTP مربوط به تأیید هشدارها.

وظایف:
- ارائه مسیر POST برای تأیید هشدار Reboot و Overnight
- دریافت هویت کاربر احراز هویت‌شده توسط کنترلر PHP زبیکس
- اعتبارسنجی ورودی‌ها و محدودیت اندازه درخواست
- فراخوانی AlertAcknowledgementService و بازگرداندن نتیجه JSON

وابستگی‌ها:
- کتابخانه استاندارد http.server
- سرویس application.alerts.acknowledgement_service

محدودیت‌ها:
- این فایل سرور HTTP را راه‌اندازی نمی‌کند.
- احراز هویت نشست زبیکس بر عهده کنترلر PHP است.
- این Handler هدرهای هویت را اعتبارسنجی می‌کند، اما مستقلاً
  صحت رمزنگاری‌شده یا امضای آن‌ها را بررسی نمی‌کند.
"""

import json
import re
from http.server import BaseHTTPRequestHandler
from urllib.parse import parse_qs, unquote, urlsplit

from interfaces.http.routes.fleet import (
    FLEET_PATH,
    VEHICLE_PATH,
    get_fleet_payload,
    get_vehicle_payload,
)


ACK_PATH = "/api/reboot-alert/ack"
SEND_VEHICLE_PROBLEMS_PATH = "/api/notifications/send-vehicle-problems"
REPORT_PATH = "/api/report"
FAILURE_TREND_PATH = "/api/failure-trend"
HEALTH_HISTORY_PATH = "/api/history"
ALERTS_HISTORY_PATH = "/api/alerts/history"
STARTUP_REPORT_PATH = "/api/startup-report"
VEHICLES_PATH = "/api/vehicles"
VEHICLES_REPORT_PATH = "/api/vehicles/report"
VEHICLE_ID_PATH_PATTERN = re.compile(r"^/api/vehicles/([0-9]+)$")
STARTUP_REPORT_QUERY_FIELDS = {"vehicle_id", "from", "to"}
MAX_STARTUP_REPORT_QUERY_SIZE = 4096
ALERTS_HISTORY_QUERY_FIELDS = {"vehicle_id", "alert_type", "from", "to"}
MAX_ALERTS_HISTORY_QUERY_SIZE = 4096
REPORT_QUERY_FIELDS = {"from", "to", "vehicle_id", "equipment", "status"}
MAX_REPORT_QUERY_SIZE = 4096
MAX_BODY_SIZE = 4096
ALLOWED_ALERT_TYPES = ("reboot", "overnight")


def create_notification_handler(
    acknowledgement_service,
    report_service=None,
    fleet_service=None,
    alerts_history_service=None,
    notification_service=None,
    vehicle_management_service=None,
):
    """Handler اختصاصی را با سرویس تزریق‌شده ایجاد می‌کند."""

    class NotificationHandler(BaseHTTPRequestHandler):

        def _send_json(self, status, payload):
            body = json.dumps(
                payload,
                ensure_ascii=False,
                separators=(",", ":"),
            ).encode("utf-8")

            self.send_response(status)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(body)

        def _error(self, status, reason):
            self._send_json(status, {
                "success": False,
                "reason": reason,
            })

        def do_GET(self):
            parsed_url = urlsplit(self.path)

            if parsed_url.path in (VEHICLES_PATH, VEHICLES_REPORT_PATH):
                if parsed_url.query:
                    self._error(400, "vehicle_management_query_not_supported")
                    return

                if vehicle_management_service is None:
                    self._error(404, "not_found")
                    return

                try:
                    if parsed_url.path == VEHICLES_PATH:
                        result = vehicle_management_service.list_vehicles()
                    else:
                        result = vehicle_management_service.get_vehicle_report()
                except Exception as error:
                    self._send_json(500, {
                        "success": False,
                        "reason": "internal_error",
                        "error_type": type(error).__name__,
                    })
                    return

                if not isinstance(result, dict):
                    self._error(500, "invalid_service_response")
                    return

                self._send_json(200, result)
                return

            if parsed_url.path == FLEET_PATH:
                if parsed_url.query:
                    self._error(400, "fleet_query_not_supported")
                    return
                if fleet_service is None:
                    self._error(404, "not_found")
                    return
                try:
                    result = get_fleet_payload(fleet_service)
                except Exception as error:
                    self._send_json(500, {
                        "success": False,
                        "reason": "internal_error",
                        "error_type": type(error).__name__,
                    })
                    return
                self._send_json(200, result)
                return

            if parsed_url.path == VEHICLE_PATH:
                try:
                    params = parse_qs(
                        parsed_url.query,
                        keep_blank_values=True,
                        strict_parsing=False,
                        max_num_fields=2,
                    )
                except ValueError:
                    self._error(400, "invalid_vehicle_parameters")
                    return

                if set(params) != {"id"}:
                    self._error(400, "invalid_vehicle_parameters")
                    return

                if len(params["id"]) != 1:
                    self._error(400, "duplicate_vehicle_id")
                    return

                vehicle_id = params["id"][0].strip()
                if not vehicle_id.isdigit():
                    self._error(400, "invalid_vehicle_id")
                    return

                if fleet_service is None:
                    self._error(404, "not_found")
                    return

                try:
                    result = get_vehicle_payload(
                        fleet_service,
                        vehicle_id,
                    )
                except ValueError:
                    self._error(400, "invalid_vehicle_id")
                    return
                except Exception as error:
                    self._send_json(500, {
                        "success": False,
                        "reason": "internal_error",
                        "error_type": type(error).__name__,
                    })
                    return

                if result is None:
                    self._error(404, "vehicle_not_found")
                    return

                self._send_json(200, result)
                return

            if parsed_url.path == HEALTH_HISTORY_PATH:
                if report_service is None:
                    self._error(404, "not_found")
                    return

                if len(parsed_url.query) > 4096:
                    self._error(413, "health_history_query_too_large")
                    return

                try:
                    parsed_params = parse_qs(
                        parsed_url.query,
                        keep_blank_values=True,
                        strict_parsing=False,
                        max_num_fields=2,
                    )

                    allowed = {"range", "vehicle_id"}
                    if set(parsed_params) - allowed:
                        self._error(400, "invalid_health_history_parameters")
                        return

                    if any(len(values) != 1 for values in parsed_params.values()):
                        self._error(400, "duplicate_health_history_parameter")
                        return

                    params = {
                        key: values[0]
                        for key, values in parsed_params.items()
                    }
                    vehicle_id = params.get("vehicle_id", "").strip()
                    if vehicle_id and not vehicle_id.isdigit():
                        self._error(400, "invalid_vehicle_id")
                        return

                    result = report_service.get_health_history(
                        params.get("range", "24h"),
                        vehicle_id or None,
                    )

                except (ValueError, TypeError):
                    self._error(400, "invalid_health_history_parameters")
                    return
                except Exception as error:
                    self._send_json(500, {
                        "success": False,
                        "reason": "internal_error",
                        "error_type": type(error).__name__,
                    })
                    return

                if not isinstance(result, dict):
                    self._error(500, "invalid_service_response")
                    return

                self._send_json(200, result)
                return

            if parsed_url.path == FAILURE_TREND_PATH:
                if parsed_url.query:
                    self._error(400, "failure_trend_query_not_supported")
                    return
                if report_service is None:
                    self._error(404, "not_found")
                    return
                try:
                    result = report_service.get_failure_trend()
                except Exception as error:
                    self._send_json(500, {
                        "success": False,
                        "reason": "internal_error",
                        "error_type": type(error).__name__,
                    })
                    return
                if not isinstance(result, dict):
                    self._error(500, "invalid_service_response")
                    return
                self._send_json(200, result)
                return

            if parsed_url.path == ALERTS_HISTORY_PATH:
                if alerts_history_service is None:
                    self._error(404, "not_found")
                    return

                if len(parsed_url.query) > MAX_ALERTS_HISTORY_QUERY_SIZE:
                    self._error(413, "alerts_history_query_too_large")
                    return

                try:
                    parsed_params = parse_qs(
                        parsed_url.query,
                        keep_blank_values=True,
                        strict_parsing=False,
                        max_num_fields=len(ALERTS_HISTORY_QUERY_FIELDS),
                    )

                    if set(parsed_params) - ALERTS_HISTORY_QUERY_FIELDS:
                        self._error(400, "invalid_alert_history_parameters")
                        return

                    if any(
                        len(values) != 1
                        for values in parsed_params.values()
                    ):
                        self._error(400, "duplicate_alert_history_parameter")
                        return

                    params = {
                        key: values[0]
                        for key, values in parsed_params.items()
                    }
                    result = alerts_history_service.get_history(params)

                except (ValueError, TypeError):
                    self._error(400, "invalid_alert_history_parameters")
                    return
                except Exception as error:
                    self._send_json(500, {
                        "success": False,
                        "reason": "internal_error",
                        "error_type": type(error).__name__,
                    })
                    return

                if not isinstance(result, dict):
                    self._error(500, "invalid_service_response")
                    return

                self._send_json(200, result)
                return

            if parsed_url.path == STARTUP_REPORT_PATH:
                if report_service is None:
                    self._error(404, "not_found")
                    return

                if len(parsed_url.query) > MAX_STARTUP_REPORT_QUERY_SIZE:
                    self._error(413, "startup_report_query_too_large")
                    return

                try:
                    parsed_params = parse_qs(
                        parsed_url.query,
                        keep_blank_values=True,
                        strict_parsing=False,
                        max_num_fields=len(STARTUP_REPORT_QUERY_FIELDS),
                    )

                    if set(parsed_params) - STARTUP_REPORT_QUERY_FIELDS:
                        self._error(400, "invalid_startup_report_parameters")
                        return

                    if any(
                        len(values) != 1
                        for values in parsed_params.values()
                    ):
                        self._error(400, "duplicate_startup_report_parameter")
                        return

                    params = {
                        key: values[0]
                        for key, values in parsed_params.items()
                    }
                    result = report_service.get_startup_report(params)

                except (ValueError, TypeError):
                    self._error(400, "invalid_startup_report_parameters")
                    return
                except Exception as error:
                    self._send_json(500, {
                        "success": False,
                        "reason": "internal_error",
                        "error_type": type(error).__name__,
                    })
                    return

                if not isinstance(result, dict):
                    self._error(500, "invalid_service_response")
                    return

                self._send_json(200, result)
                return

            if parsed_url.path != REPORT_PATH:
                self._error(405, "method_not_allowed")
                return

            if report_service is None:
                self._error(404, "not_found")
                return

            if len(parsed_url.query) > MAX_REPORT_QUERY_SIZE:
                self._error(413, "report_query_too_large")
                return

            try:
                parsed_params = parse_qs(
                    parsed_url.query,
                    keep_blank_values=True,
                    strict_parsing=False,
                    max_num_fields=len(REPORT_QUERY_FIELDS),
                )

                if set(parsed_params) - REPORT_QUERY_FIELDS:
                    self._error(400, "invalid_report_parameters")
                    return

                if any(len(values) != 1 for values in parsed_params.values()):
                    self._error(400, "duplicate_report_parameter")
                    return

                params = {
                    key: values[0]
                    for key, values in parsed_params.items()
                }

                result = report_service.get_status_segment_report(params)

            except (ValueError, TypeError):
                self._error(400, "invalid_report_parameters")
                return
            except Exception as error:
                self._send_json(500, {
                    "success": False,
                    "reason": "internal_error",
                    "error_type": type(error).__name__,
                })
                return

            if not isinstance(result, dict):
                self._error(500, "invalid_service_response")
                return

            self._send_json(200, result)

        def do_POST(self):
            if self.path not in (
                ACK_PATH,
                SEND_VEHICLE_PROBLEMS_PATH,
                VEHICLES_PATH,
            ):
                self._error(404, "not_found")
                return

            is_vehicle_notification = (
                self.path == SEND_VEHICLE_PROBLEMS_PATH
            )
            is_vehicle_management_add = self.path == VEHICLES_PATH

            raw_user_id = self.headers.get("X-Zabbix-User-ID", "").strip()
            username = self.headers.get("X-Zabbix-Username", "").strip()
            encoded_name = self.headers.get("X-Zabbix-User-Name", "")

            if (
                not raw_user_id.isdigit()
                or not username
                or len(username) > 128
                or any(ord(char) < 32 or ord(char) == 127 for char in username)
            ):
                self._error(401, "invalid_user_identity")
                return

            try:
                full_name = unquote(
                    encoded_name,
                    encoding="utf-8",
                    errors="strict",
                )
            except (UnicodeDecodeError, ValueError):
                self._error(400, "invalid_user_name")
                return

            if (
                len(full_name) > 256
                or any(ord(char) < 32 or ord(char) == 127 for char in full_name)
            ):
                self._error(400, "invalid_user_name")
                return

            raw_length = self.headers.get("Content-Length")
            if raw_length is None or not raw_length.isdigit():
                self._error(400, "invalid_content_length")
                return

            body_length = int(raw_length)
            if body_length < 1 or body_length > MAX_BODY_SIZE:
                self._error(413, "request_body_size_invalid")
                return

            try:
                raw_body = self.rfile.read(body_length)
                if len(raw_body) != body_length:
                    self._error(400, "incomplete_request_body")
                    return

                payload = json.loads(raw_body.decode("utf-8"))
            except (UnicodeDecodeError, json.JSONDecodeError):
                self._error(400, "invalid_json")
                return

            if not isinstance(payload, dict):
                self._error(400, "invalid_request")
                return

            if is_vehicle_management_add:
                if set(payload) != {"vehicle_id"}:
                    self._error(400, "invalid_vehicle_request")
                    return

                if vehicle_management_service is None:
                    self._error(503, "vehicle_management_unavailable")
                    return

                vehicle_id = str(payload.get("vehicle_id", "")).strip()
                if not vehicle_id.isdigit():
                    self._error(400, "invalid_vehicle_id")
                    return

                try:
                    result = vehicle_management_service.add_vehicle(vehicle_id)
                except ValueError:
                    self._error(400, "invalid_vehicle_id")
                    return
                except Exception as error:
                    self._send_json(500, {
                        "success": False,
                        "reason": "internal_error",
                        "error_type": type(error).__name__,
                    })
                    return

                if not isinstance(result, dict):
                    self._error(500, "invalid_service_response")
                    return

                if result.get("success") is False:
                    self._send_json(422, result)
                    return

                self._send_json(200, result)
                return

            vehicle_id = str(payload.get("vehicle_id", "")).strip()

            if not vehicle_id.isdigit():
                self._error(400, "invalid_vehicle_id")
                return

            if is_vehicle_notification:
                if notification_service is None:
                    self._error(503, "notification_service_unavailable")
                    return

                notification_actor = {
                    "user_id": raw_user_id,
                    "username": username,
                    "full_name": full_name,
                }

                try:
                    result = notification_service.send_vehicle_problems(
                        vehicle_id,
                        actor=notification_actor,
                    )
                except Exception:
                    self._send_json(502, {
                        "success": False,
                        "error": "Unable to send vehicle notification",
                    })
                    return

                if not all(
                    hasattr(result, field)
                    for field in ("success", "sent", "problem_count")
                ):
                    self._error(500, "invalid_service_response")
                    return

                if not result.success:
                    self._send_json(502, {
                        "success": False,
                        "error": "Unable to send vehicle notification",
                    })
                    return

                if result.sent:
                    response = {
                        "success": True,
                        "sent": True,
                        "problem_count": result.problem_count,
                        "message_id": result.message_id,
                        "message": "گزارش مشکلات با موفقیت ارسال شد.",
                    }
                else:
                    response = {
                        "success": True,
                        "sent": False,
                        "problem_count": result.problem_count,
                        "message": "برای این خودرو مشکل فعالی وجود ندارد.",
                    }

                self._send_json(200, response)
                return

            alert_type = payload.get("alert_type", "reboot")
            if alert_type not in ALLOWED_ALERT_TYPES:
                self._error(400, "invalid_alert_type")
                return

            actor = {
                "userid": raw_user_id,
                "username": username,
                "name": full_name,
            }

            try:
                result = acknowledgement_service.acknowledge(
                    vehicle_id=vehicle_id,
                    alert_type=alert_type,
                    acknowledged_by=actor,
                )
            except Exception as error:
                # جزئیات خطا و اطلاعات داخلی در پاسخ HTTP افشا نمی‌شوند.
                self._send_json(500, {
                    "success": False,
                    "reason": "internal_error",
                    "error_type": type(error).__name__,
                })
                return

            if not isinstance(result, dict):
                self._error(500, "invalid_service_response")
                return

            self._send_json(200, result)

        def do_DELETE(self):
            parsed_url = urlsplit(self.path)
            match = VEHICLE_ID_PATH_PATTERN.fullmatch(parsed_url.path)

            if match is None:
                self._error(404, "not_found")
                return

            if parsed_url.query:
                self._error(400, "vehicle_management_query_not_supported")
                return

            if vehicle_management_service is None:
                self._error(503, "vehicle_management_unavailable")
                return

            raw_user_id = self.headers.get("X-Zabbix-User-ID", "").strip()
            username = self.headers.get("X-Zabbix-Username", "").strip()
            encoded_name = self.headers.get("X-Zabbix-User-Name", "")

            if (
                not raw_user_id.isdigit()
                or not username
                or len(username) > 128
                or any(ord(char) < 32 or ord(char) == 127 for char in username)
            ):
                self._error(401, "invalid_user_identity")
                return

            try:
                full_name = unquote(
                    encoded_name,
                    encoding="utf-8",
                    errors="strict",
                )
            except (UnicodeDecodeError, ValueError):
                self._error(400, "invalid_user_name")
                return

            if (
                len(full_name) > 256
                or any(ord(char) < 32 or ord(char) == 127 for char in full_name)
            ):
                self._error(400, "invalid_user_name")
                return

            vehicle_id = match.group(1)

            try:
                result = vehicle_management_service.remove_vehicle(vehicle_id)
            except ValueError:
                self._error(400, "invalid_vehicle_id")
                return
            except Exception as error:
                import logging
                logging.getLogger(__name__).exception(
                    "Vehicle removal failed: vehicle_id=%s error_type=%s",
                    vehicle_id,
                    type(error).__name__,
                )
                self._send_json(500, {
                    "success": False,
                    "reason": "internal_error",
                    "error_type": type(error).__name__,
                })
                return

            if not isinstance(result, dict):
                self._error(500, "invalid_service_response")
                return

            self._send_json(200, result)

        def log_message(self, format_string, *args):
            # بدنه درخواست و هدرهای هویتی در لاگ ثبت نمی‌شوند.
            super().log_message(format_string, *args)

    return NotificationHandler
