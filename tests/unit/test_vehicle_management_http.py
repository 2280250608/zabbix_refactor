# -*- coding: utf-8 -*-

import json
import threading
import unittest
from http.server import ThreadingHTTPServer
from urllib.error import HTTPError
from urllib.request import Request, urlopen
from unittest.mock import Mock

from interfaces.http.routes.notifications import create_notification_handler


class VehicleManagementHTTPTests(unittest.TestCase):

    def setUp(self):
        self.ack = Mock()
        self.management = Mock()

        self.management.list_vehicles.return_value = {
            "count": 2,
            "vehicles": [
                {"vehicle_id": "1002", "enabled": True},
                {"vehicle_id": "1003", "enabled": False},
            ],
        }
        self.management.get_vehicle_report.return_value = {
            "count": 1,
            "rows": [
                {
                    "vehicle_id": "1002",
                    "enabled": True,
                    "status": "healthy",
                }
            ],
        }
        self.management.add_vehicle.return_value = {
            "success": True,
            "vehicle_id": "1050",
            "mode": "existing_host",
            "membership_changed": True,
        }
        self.management.remove_vehicle.return_value = {
            "success": True,
            "vehicle_id": "1050",
            "membership_changed": True,
        }

        handler = create_notification_handler(
            self.ack,
            vehicle_management_service=self.management,
        )
        self.server = ThreadingHTTPServer(("127.0.0.1", 0), handler)
        self.thread = threading.Thread(
            target=self.server.serve_forever,
            daemon=True,
        )
        self.thread.start()
        self.base_url = "http://127.0.0.1:{}".format(
            self.server.server_address[1]
        )

    def tearDown(self):
        self.server.shutdown()
        self.server.server_close()
        self.thread.join(timeout=3)

    def _request(self, method, path, body=None, headers=None):
        request_headers = dict(headers or {})
        data = None

        if body is not None:
            data = json.dumps(body).encode("utf-8")
            request_headers["Content-Type"] = "application/json"
            request_headers["Content-Length"] = str(len(data))

        request = Request(
            self.base_url + path,
            data=data,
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

    def _identity(self):
        return {
            "X-Zabbix-User-ID": "7",
            "X-Zabbix-Username": "operator",
            "X-Zabbix-User-Name": "%D9%85%D8%AF%DB%8C%D8%B1",
        }

    def test_get_management_list_includes_disabled_hosts(self):
        status, payload = self._request("GET", "/api/vehicles")

        self.assertEqual(status, 200)
        self.assertEqual(payload["count"], 2)
        self.assertFalse(payload["vehicles"][1]["enabled"])
        self.management.list_vehicles.assert_called_once_with()

    def test_get_vehicle_report_returns_active_rows(self):
        status, payload = self._request("GET", "/api/vehicles/report")

        self.assertEqual(status, 200)
        self.assertEqual(payload["count"], 1)
        self.assertEqual(payload["rows"][0]["vehicle_id"], "1002")
        self.management.get_vehicle_report.assert_called_once_with()

    def test_get_management_routes_reject_query_parameters(self):
        status, payload = self._request(
            "GET",
            "/api/vehicles?unexpected=1",
        )

        self.assertEqual(status, 400)
        self.assertEqual(
            payload["reason"],
            "vehicle_management_query_not_supported",
        )
        self.management.list_vehicles.assert_not_called()

    def test_post_add_requires_user_identity(self):
        status, payload = self._request(
            "POST",
            "/api/vehicles",
            body={"vehicle_id": "1050"},
        )

        self.assertEqual(status, 401)
        self.management.add_vehicle.assert_not_called()

    def test_post_add_existing_vehicle(self):
        status, payload = self._request(
            "POST",
            "/api/vehicles",
            body={"vehicle_id": "1050"},
            headers=self._identity(),
        )

        self.assertEqual(status, 200)
        self.assertTrue(payload["success"])
        self.assertEqual(payload["mode"], "existing_host")
        self.management.add_vehicle.assert_called_once_with("1050")

    def test_post_add_rejects_extra_body_fields(self):
        status, payload = self._request(
            "POST",
            "/api/vehicles",
            body={"vehicle_id": "1050", "host": "unexpected"},
            headers=self._identity(),
        )

        self.assertEqual(status, 400)
        self.management.add_vehicle.assert_not_called()

    def test_delete_requires_user_identity(self):
        status, payload = self._request(
            "DELETE",
            "/api/vehicles/1050",
        )

        self.assertEqual(status, 401)
        self.management.remove_vehicle.assert_not_called()

    def test_delete_removes_vehicle_membership(self):
        status, payload = self._request(
            "DELETE",
            "/api/vehicles/1050",
            headers=self._identity(),
        )

        self.assertEqual(status, 200)
        self.assertTrue(payload["success"])
        self.management.remove_vehicle.assert_called_once_with("1050")

    def test_delete_rejects_non_numeric_id(self):
        status, payload = self._request(
            "DELETE",
            "/api/vehicles/abc",
            headers=self._identity(),
        )

        self.assertEqual(status, 404)
        self.management.remove_vehicle.assert_not_called()


if __name__ == "__main__":
    unittest.main()
