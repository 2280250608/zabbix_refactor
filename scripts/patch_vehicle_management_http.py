#!/usr/bin/env python3
# -*- coding: utf-8 -*-

from pathlib import Path
from datetime import datetime
import shutil

ROOT = Path(__file__).resolve().parents[1]
STAMP = datetime.now().strftime("%Y%m%d-%H%M%S")


def patch_file(relative_path, replacements):
    path = ROOT / relative_path
    source = path.read_text(encoding="utf-8")
    updated = source

    for old, new in replacements:
        count = updated.count(old)
        if count != 1:
            raise RuntimeError(
                "{}: expected one match, found {}".format(relative_path, count)
            )
        updated = updated.replace(old, new, 1)

    if updated == source:
        raise RuntimeError("{}: no changes produced".format(relative_path))

    backup = path.with_name(path.name + ".bak-vehicle-http-" + STAMP)
    shutil.copy2(str(path), str(backup))
    path.write_text(updated, encoding="utf-8")
    print("PASS: {} -> {}".format(relative_path, backup.name))


patch_file("app/core/container.py", [
(
"""from application.fleet.service import FleetService
""",
"""from application.fleet.service import FleetService
from application.vehicles.management_service import VehicleManagementService
"""
),
(
"""    return (
        acknowledgement_service,
        report_service,
        fleet_service,
        alerts_history_service,
        notification_service,
    )
""",
"""    vehicle_management_service = VehicleManagementService.build(
        config=config,
        client=client,
        fleet_service=fleet_service,
    )

    return (
        acknowledgement_service,
        report_service,
        fleet_service,
        alerts_history_service,
        notification_service,
        vehicle_management_service,
    )
"""
),
])

patch_file("interfaces/http/app.py", [
(
"""        notification_service,
    ) = build_http_services()
""",
"""        notification_service,
        vehicle_management_service,
    ) = build_http_services()
"""
),
(
"""        alerts_history_service,
        notification_service,
    )
""",
"""        alerts_history_service,
        notification_service,
        vehicle_management_service=vehicle_management_service,
    )
"""
),
])

patch_file("interfaces/http/routes/notifications.py", [
(
"""import json
from http.server import BaseHTTPRequestHandler
""",
"""import json
import re
from http.server import BaseHTTPRequestHandler
"""
),
(
"""STARTUP_REPORT_PATH = "/api/startup-report"
""",
"""STARTUP_REPORT_PATH = "/api/startup-report"
VEHICLES_PATH = "/api/vehicles"
VEHICLES_REPORT_PATH = "/api/vehicles/report"
VEHICLE_ID_PATH_PATTERN = re.compile(r"^/api/vehicles/([0-9]+)$")
"""
),
(
"""    notification_service=None,
):
""",
"""    notification_service=None,
    vehicle_management_service=None,
):
"""
),
(
"""        def do_GET(self):
            parsed_url = urlsplit(self.path)

            if parsed_url.path == FLEET_PATH:
""",
"""        def do_GET(self):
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
"""
),
(
"""        def do_POST(self):
            if self.path not in (ACK_PATH, SEND_VEHICLE_PROBLEMS_PATH):
                self._error(404, "not_found")
                return

            is_vehicle_notification = (
                self.path == SEND_VEHICLE_PROBLEMS_PATH
            )
""",
"""        def do_POST(self):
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
"""
),
(
"""            if not isinstance(payload, dict):
                self._error(400, "invalid_request")
                return

            vehicle_id = str(payload.get("vehicle_id", "")).strip()

            if not vehicle_id.isdigit():
""",
"""            if not isinstance(payload, dict):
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
"""
),
(
"""        def log_message(self, format_string, *args):
""",
"""        def do_DELETE(self):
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
"""
),
])

print("")
print("PASS: Vehicle management HTTP routes connected.")
print("No Zabbix API request or service restart was performed.")
