import json
import threading
import unittest
from http.server import ThreadingHTTPServer
from urllib.error import HTTPError
from urllib.request import urlopen

from interfaces.http.routes.notifications import create_notification_handler


class FakeAcknowledgementService:
    pass


class FakeFleetService:
    def get_vehicle(self, vehicle_id):
        if vehicle_id != "1050":
            return None
        return {
            "vehicle_id": "1050",
            "host_id": "1001",
            "health": {"status": "healthy"},
        }

    def get_fleet(self):
        return {
            "generated_at": 1700000000,
            "counts": {
                "total": 1,
                "healthy": 1,
                "healthy_with_data": 1,
                "healthy_without_data": 0,
                "problem": 0,
                "problem_with_data": 0,
                "problem_without_data": 0,
                "unknown": 0,
                "disconnected": 0,
                "status_distribution": {
                    "healthy": 1,
                    "problem": 0,
                    "unknown": 0,
                    "disconnected": 0,
                },
            },
            "vehicles": [
                {"vehicle_id": "1050", "health": {"status": "healthy"}}
            ],
        }


class TestFleetHttpRoute(unittest.TestCase):
    def setUp(self):
        handler = create_notification_handler(
            FakeAcknowledgementService(),
            fleet_service=FakeFleetService(),
        )
        self.server = ThreadingHTTPServer(("127.0.0.1", 0), handler)
        self.thread = threading.Thread(
            target=self.server.serve_forever,
            daemon=True,
        )
        self.thread.start()
        self.base_url = "http://127.0.0.1:{0}".format(
            self.server.server_address[1]
        )

    def tearDown(self):
        self.server.shutdown()
        self.server.server_close()
        self.thread.join(timeout=2)

    def test_get_fleet_returns_service_payload(self):
        with urlopen(self.base_url + "/api/fleet") as response:
            payload = json.loads(response.read().decode("utf-8"))

        self.assertEqual(response.status, 200)
        self.assertEqual(payload["counts"]["total"], 1)
        self.assertEqual(payload["vehicles"][0]["vehicle_id"], "1050")

    def test_get_fleet_rejects_query_parameters(self):
        with self.assertRaises(HTTPError) as context:
            urlopen(self.base_url + "/api/fleet?vehicle_id=1050")

        self.assertEqual(context.exception.code, 400)
        payload = json.loads(context.exception.read().decode("utf-8"))
        self.assertEqual(payload["reason"], "fleet_query_not_supported")

    def test_get_vehicle_returns_details(self):
        with urlopen(self.base_url + "/api/vehicle?id=1050") as response:
            payload = json.loads(response.read().decode("utf-8"))

        self.assertEqual(response.status, 200)
        self.assertEqual(payload["vehicle_id"], "1050")
        self.assertEqual(payload["health"]["status"], "healthy")

    def test_get_vehicle_rejects_invalid_id(self):
        with self.assertRaises(HTTPError) as context:
            urlopen(self.base_url + "/api/vehicle?id=abc")

        self.assertEqual(context.exception.code, 400)

    def test_get_vehicle_returns_404_when_missing(self):
        with self.assertRaises(HTTPError) as context:
            urlopen(self.base_url + "/api/vehicle?id=9999")

        self.assertEqual(context.exception.code, 404)
        payload = json.loads(context.exception.read().decode("utf-8"))
        self.assertEqual(payload["reason"], "vehicle_not_found")

    def test_get_vehicle_rejects_duplicate_id(self):
        with self.assertRaises(HTTPError) as context:
            urlopen(
                self.base_url + "/api/vehicle?id=1050&id=1051"
            )

        self.assertEqual(context.exception.code, 400)

    def test_get_fleet_without_service_returns_not_found(self):
        handler = create_notification_handler(
            FakeAcknowledgementService()
        )
        server = ThreadingHTTPServer(("127.0.0.1", 0), handler)
        thread = threading.Thread(
            target=server.serve_forever,
            daemon=True,
        )
        thread.start()

        try:
            url = "http://127.0.0.1:{0}/api/fleet".format(
                server.server_address[1]
            )
            with self.assertRaises(HTTPError) as context:
                urlopen(url)

            self.assertEqual(context.exception.code, 404)
        finally:
            server.shutdown()
            server.server_close()
            thread.join(timeout=2)


if __name__ == "__main__":
    unittest.main()
