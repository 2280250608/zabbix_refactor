import unittest

from application.fleet.presenters.vehicle_presenter import (
    normalize_status,
    present_equipment,
    present_vehicle_health,
)


class VehiclePresenterTests(unittest.TestCase):

    def test_normalizes_status_vocabulary(self):
        self.assertEqual(normalize_status("available"), "healthy")
        self.assertEqual(normalize_status("unavailable"), "problem")
        self.assertEqual(normalize_status("disconnected"), "disconnected")
        self.assertEqual(normalize_status("invalid"), "unknown")

    def test_presents_router_checks_and_metrics(self):
        result = present_equipment({
            "router": {
                "status": "healthy",
                "snmp_status": "unknown",
                "ping_status": "available",
                "items": {
                    "Mikrotik: ICMP loss": 0.0,
                    "Mikrotik: ICMP response time": 12.5,
                },
            }
        })

        router = result["router"]
        self.assertEqual(router["status"], "healthy")
        self.assertEqual(router["checks"]["snmp"]["status"], "unknown")
        self.assertEqual(router["checks"]["ping"]["status"], "healthy")
        self.assertEqual(router["metrics"]["icmp_loss"]["value"], 0.0)
        self.assertEqual(router["metrics"]["response_time"]["unit"], "ms")

    def test_presents_severe_network_instability(self):
        result = present_equipment({
            "router": {
                "status": "healthy",
                "snmp_status": "healthy",
                "ping_status": "available",
                "items": {},
                "severe_network_instability": {
                    "severe": True,
                    "transitions": 4,
                    "sample_count": 5,
                    "window_size": 5,
                    "start_clock": 100,
                    "end_clock": 340,
                },
            }
        })

        router = result["router"]
        self.assertEqual(router["status"], "healthy")
        self.assertTrue(router["severe_network_instability"]["severe"])
        self.assertEqual(
            router["severe_network_instability"]["transitions"], 4
        )
        self.assertEqual(
            router["severe_network_instability"]["start_clock"], 100
        )

    def test_presents_unstable_router_ping(self):
        result = present_equipment({
            "router": {
                "status": "unknown",
                "snmp_status": "unknown",
                "ping_status": "unstable",
                "items": {},
            }
        })

        self.assertEqual(
            result["router"]["checks"]["ping"]["status"], "unstable"
        )
        self.assertEqual(result["router"]["status"], "unknown")

    def test_does_not_treat_missing_metric_as_zero(self):
        result = present_equipment({
            "router": {
                "status": "unknown",
                "snmp_status": "unknown",
                "ping_status": "unknown",
                "items": {
                    "Mikrotik: ICMP loss": "unknown",
                },
            }
        })

        self.assertEqual(result["router"]["metrics"], {})

    def test_presents_nvr_checks(self):
        result = present_equipment({
            "nvr": {
                "status": "problem",
                "items": {
                    "NVR: ICMP ping": "problem",
                    "NVR: HTTP service status": "healthy",
                    "NVR: RTSP service status": "unknown",
                },
            }
        })

        self.assertEqual(
            result["nvr"]["checks"]["ping"]["status"], "problem"
        )
        self.assertEqual(
            result["nvr"]["checks"]["http"]["status"], "healthy"
        )
        self.assertEqual(
            result["nvr"]["checks"]["rtsp"]["status"], "unknown"
        )

    def test_presents_camera_items(self):
        result = present_equipment({
            "cameras": {
                "status": "problem",
                "healthy": 1,
                "failed": 1,
                "unknown": 1,
                "minimum_healthy": 2,
                "cameras": [
                    {
                        "camera": 1,
                        "status": "healthy",
                        "ping": "available",
                        "snapshot": "available",
                    },
                    {
                        "camera": 2,
                        "status": "problem",
                        "ping": "unavailable",
                        "snapshot": "available",
                    },
                ],
            }
        })

        cameras = result["cameras"]
        self.assertEqual(cameras["summary"]["healthy"], 1)
        self.assertEqual(cameras["items"][0]["id"], 1)
        self.assertEqual(
            cameras["items"][1]["checks"]["ping"]["status"], "problem"
        )

    def test_preserves_health_and_does_not_mutate_input(self):
        source = {
            "status": "problem",
            "problems": ["NVR unavailable"],
            "notifications": [{"type": "router"}],
            "equipment": {
                "router": {
                    "status": "healthy",
                    "snmp_status": "unknown",
                    "ping_status": "available",
                    "items": {},
                }
            },
        }
        original = {
            "status": source["status"],
            "problems": list(source["problems"]),
            "notifications": list(source["notifications"]),
            "equipment": {
                "router": dict(source["equipment"]["router"])
            },
        }

        result = present_vehicle_health(source)

        self.assertEqual(result["schema_version"], 1)
        self.assertEqual(result["health"]["status"], "problem")
        self.assertEqual(result["health"]["problems"], ["NVR unavailable"])
        self.assertNotIn("equipment", result["health"])
        self.assertNotIn("notifications", result["health"])
        self.assertEqual(source, original)


if __name__ == "__main__":
    unittest.main()
