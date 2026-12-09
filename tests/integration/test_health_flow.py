"""
مسئولیت: آزمون یکپارچگی سرویس ارزیابی سلامت خودرو.
وظایف: اتصال Repository ساختگی به HealthService و بررسی نتیجه نهایی.
وابستگی‌ها: unittest و سرویس Health.
محدودیت: آزمون بدون دسترسی به Zabbix واقعی اجرا می‌شود.
"""

import unittest
import time

from application.health.service import HealthService


class FakeRepository:
    def __init__(self, items=None, history=None):
        self.items = items or []
        self.history = history or []

    def get_history(self, item_id, limit=3):
        return self.history[-limit:]

    def get_host(self, host_id):
        return {"hostid": str(host_id), "host": "1050", "name": "Vehicle 1050"}

    def get_active_triggers(self, host_id, minimum_severity):
        return []

    def get_host_items(self, host_id):
        return self.items


class HealthFlowTests(unittest.TestCase):
    def test_missing_required_data_results_in_unknown(self):
        config = {
            "health": {
                "problem_severity_threshold": 2,
                "data_timeout": 180,
                "unknown_if_no_data": True,
            },
            "equipment_rules": {
                "router": {
                    "enabled": True, "required": True, "data_timeout": 180,
                    "wifi": {"enabled": False},
                },
                "nvr": {
                    "enabled": True, "required": True, "data_timeout": 180,
                },
                "cameras": {
                    "enabled": True, "required": True, "data_timeout": 180,
                    "count": 3, "minimum_healthy": 3,
                },
                "board": {"enabled": False},
                "pos": {"enabled": False},
            },
            "status_rules": {"unknown": "بدون داده"},
        }

        service = HealthService(
            repository=FakeRepository(), config=config
        )
        result = service.evaluate_vehicle("10648")

        self.assertEqual(result["host_name"], "Vehicle 1050")
        self.assertEqual(result["status"], "unknown")
        self.assertGreaterEqual(len(result["unknowns"]), 1)

    def test_router_disconnection_marks_downstream_equipment_unknown(self):
        now = int(time.time())

        def make_item(name, value, item_id):
            return {
                "itemid": item_id,
                "name": name,
                "lastvalue": str(value),
                "lastclock": str(now - 1),
                "state": "0",
            }

        items = [
            make_item("Mikrotik: SNMP agent availability", 1, "snmp"),
            make_item("Mikrotik: ICMP ping", 0, "router-ping"),
            make_item("Mikrotik: ICMP loss", 100, "router-loss"),
            make_item("Interface wifi1(): Operational status", 0, "wifi"),
            make_item("NVR: ICMP ping", 0, "nvr-ping"),
            make_item("NVR: HTTP service status", 0, "nvr-http"),
            make_item("NVR: RTSP service status", 0, "nvr-rtsp"),
        ]

        for number in range(1, 4):
            items.extend([
                make_item("Camera %d: ICMP ping" % number, 0,
                          "camera-ping-%d" % number),
                make_item("Camera %d: Snapshot availability (Worker)" % number, 0,
                          "camera-snapshot-%d" % number),
            ])

        repository = FakeRepository(
            items=items,
        )

        config = {
            "health": {
                "problem_severity_threshold": 2,
                "data_timeout": 180,
                "unknown_if_no_data": True,
            },
            "equipment_rules": {
                "router": {
                    "enabled": True,
                    "required": True,
                    "data_timeout": 180,
                    "wifi": {
                        "enabled": True,
                        "interface_name": "wifi1",
                        "interface_status_affects_health": True,
                    },
                },
                "nvr": {
                    "enabled": True,
                    "required": True,
                    "data_timeout": 180,
                },
                "cameras": {
                    "enabled": True,
                    "required": True,
                    "data_timeout": 180,
                    "count": 3,
                    "minimum_healthy": 3,
                },
                "board": {"enabled": False},
                "pos": {"enabled": False},
            },
            "status_rules": {},
        }

        service = HealthService(repository=repository, config=config)
        result = service.evaluate_vehicle("10648")
        equipment = result["equipment"]

        self.assertEqual(result["status"], "disconnected")
        self.assertEqual(equipment["router"]["status"], "disconnected")

        self.assertEqual(equipment["wifi"]["status"], "unknown")

        self.assertEqual(equipment["nvr"]["status"], "unknown")
        self.assertTrue(
            all(value == "unknown"
                for value in equipment["nvr"]["items"].values())
        )

        cameras = equipment["cameras"]
        self.assertEqual(cameras["status"], "unknown")
        self.assertEqual(cameras["failed"], 0)
        self.assertEqual(cameras["unknown"], 3)

        for camera in cameras["cameras"]:
            self.assertEqual(camera["status"], "unknown")
            self.assertEqual(camera["ping"], "unknown")
            self.assertEqual(camera["snapshot"], "unknown")


if __name__ == "__main__":
    unittest.main()
