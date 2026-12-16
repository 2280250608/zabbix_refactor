"""
مسئولیت: آزمون واحد منطق Health و ارزیاب‌های تجهیزات.
وظایف: بررسی تازگی داده، اولویت وضعیت، ارزیابی تجهیزات و نگاشت ارسال.
وابستگی‌ها: unittest و Mock.
محدودیت: هیچ ارتباط واقعی با Zabbix یا zabbix_sender برقرار نمی‌شود.
"""

import unittest
import time
from unittest.mock import Mock

from application.health.evaluators.base import is_data_fresh, find_item
from application.health.evaluator import HealthEvaluator
from application.fleet.presenters.vehicle_presenter import present_vehicle_health
from application.health.evaluators.router import RouterEvaluator
from application.health.evaluators.nvr import NVREvaluator
from application.health.evaluators.camera import CameraEvaluator
from application.health.evaluators.wifi import WiFiEvaluator
from application.health.status_resolver import resolve_status
from infrastructure.zabbix.health_sender import HealthSender


NOW = int(time.time())


def item(name, value="1", clock=NOW, state="0", item_id="1"):
    return {
        "itemid": item_id, "name": name, "lastvalue": value,
        "lastclock": str(clock), "state": state,
    }


class HealthBaseTests(unittest.TestCase):
    def test_freshness_rejects_missing_and_stale(self):
        self.assertFalse(is_data_fresh(None, 180, NOW))
        self.assertFalse(is_data_fresh(item("x", clock=NOW - 181), 180, NOW))
        self.assertTrue(is_data_fresh(item("x"), 180, NOW))

    def test_find_item_uses_latest(self):
        found = find_item([
            item("x", clock=NOW - 20),
            item("x", clock=NOW - 5),
        ], "x")
        self.assertEqual(found["lastclock"], str(NOW - 5))

    def test_status_precedence(self):
        self.assertEqual(resolve_status(True, [], []), "disconnected")
        self.assertEqual(
            resolve_status(False, [1], [1], router_unstable=True),
            "unstable"
        )
        self.assertEqual(resolve_status(False, [1], [1]), "problem")
        self.assertEqual(resolve_status(False, [], [1]), "unknown")
        self.assertEqual(resolve_status(False, [], [], False), "healthy")

    def test_router_disconnect_marks_all_downstream_equipment_unknown(self):
        equipment = {
            "router": {
                "status": "disconnected",
                "problems": [{"name": "router"}],
            },
            "wifi": {
                "status": "problem",
                "interface_status": 0,
                "problems": [{"name": "wifi"}],
                "active_triggers": [{"name": "wifi trigger"}],
            },
            "nvr": {
                "status": "problem",
                "items": {
                    "NVR: ICMP ping": "problem",
                    "NVR: HTTP service status": "problem",
                    "NVR: RTSP service status": "healthy",
                },
                "problems": [{"name": "nvr"}],
                "active_triggers": [{"name": "nvr trigger"}],
            },
            "cameras": {
                "status": "problem",
                "healthy": 1,
                "failed": 2,
                "unknown": 0,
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
                        "snapshot": "unavailable",
                    },
                ],
                "problems": [{"name": "camera"}],
            },
        }

        HealthEvaluator._mark_downstream_unknown(equipment)

        self.assertEqual(equipment["router"]["status"], "disconnected")

        for name in ("wifi", "nvr", "cameras"):
            self.assertEqual(equipment[name]["status"], "unknown")
            self.assertEqual(equipment[name]["problems"], [])
            self.assertTrue(equipment[name]["unknowns"])

        self.assertIsNone(equipment["wifi"]["interface_status"])
        self.assertEqual(equipment["nvr"]["active_triggers"], [])
        self.assertTrue(
            all(value == "unknown" for value in equipment["nvr"]["items"].values())
        )

        cameras = equipment["cameras"]
        self.assertEqual(cameras["healthy"], 0)
        self.assertEqual(cameras["failed"], 0)
        self.assertEqual(cameras["unknown"], 2)

        for camera in cameras["cameras"]:
            self.assertEqual(camera["status"], "unknown")
            self.assertEqual(camera["ping"], "unknown")
            self.assertEqual(camera["snapshot"], "unknown")


class HealthEvaluatorIntegrationTests(unittest.TestCase):
    def test_confirmed_router_disconnect_hides_downstream_failures(self):
        repo = Mock()
        repo.get_host.return_value = {"name": "Vehicle 1002"}

        items = [
            item("Mikrotik: SNMP agent availability", "1"),
            item("Mikrotik: ICMP ping", "0", item_id="router-ping"),
            item("Mikrotik: ICMP loss", "100", item_id="router-loss"),
            item("Interface wifi1(): Operational status", "0"),
            item("NVR: ICMP ping", "0"),
            item("NVR: HTTP service status", "0"),
            item("NVR: RTSP service status", "1"),
        ]

        for number in (1, 2):
            items.extend([
                item("Camera %d: ICMP ping" % number, "0"),
                item(
                    "Camera %d: Snapshot availability (Worker)" % number,
                    "0",
                ),
            ])

        repo.get_host_items.return_value = items
        repo.get_active_triggers.return_value = []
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
                    "wifi": {
                        "enabled": True,
                        "interface_name": "wifi1",
                        "interface_status_affects_health": True,
                    },
                },
                "nvr": {"enabled": True, "required": True},
                "cameras": {
                    "enabled": True,
                    "required": True,
                    "count": 2,
                    "minimum_healthy": 2,
                },
            },
            "status_rules": {},
        }

        evaluator = HealthEvaluator(
            repo, config, clock=lambda: NOW
        )
        result = evaluator.evaluate("10649")

        self.assertEqual(result["status"], "disconnected")
        self.assertEqual(result["disconnected_count"], 1)
        self.assertEqual(result["problems"], [])

        for name in ("wifi", "nvr", "cameras"):
            self.assertEqual(result["equipment"][name]["status"], "unknown")
            self.assertEqual(result["equipment"][name]["problems"], [])
            self.assertEqual(result["equipment"][name]["active_triggers"], [])

        public = present_vehicle_health(result)
        self.assertEqual(public["health"]["status"], "disconnected")
        self.assertEqual(public["equipment"]["router"]["status"], "disconnected")

        for name in ("wifi", "nvr", "cameras"):
            self.assertEqual(public["equipment"][name]["status"], "unknown")

        self.assertEqual(
            public["equipment"]["nvr"]["checks"],
            {
                "ping": {"status": "unknown"},
                "http": {"status": "unknown"},
                "rtsp": {"status": "unknown"},
            },
        )

        for camera in public["equipment"]["cameras"]["items"]:
            self.assertEqual(camera["status"], "unknown")
            self.assertEqual(camera["checks"]["ping"]["status"], "unknown")
            self.assertEqual(camera["checks"]["snapshot"]["status"], "unknown")


class RouterEvaluatorTests(unittest.TestCase):
    def setUp(self):
        self.repo = Mock()
        self.evaluator = RouterEvaluator(self.repo, clock=lambda: NOW)

    def evaluate_router(
        self, ping="1", loss="0", ping_clock=NOW,
        loss_clock=NOW, include_snmp=True,
        ping_state="0", loss_state="0"
    ):
        items = []

        if include_snmp:
            items.append(item("Mikrotik: SNMP agent availability"))

        items.extend([
            item(
                "Mikrotik: ICMP ping", ping,
                clock=ping_clock, state=ping_state, item_id="ping"
            ),
            item(
                "Mikrotik: ICMP loss", loss,
                clock=loss_clock, state=loss_state, item_id="loss"
            ),
        ])

        return self.evaluator.evaluate(
            items, [], {}, 180, 2
        )

    def test_loss_threshold_boundaries(self):
        cases = (
            ("0", "available"),
            ("2", "available"),
            ("2.01", "unstable"),
            ("98", "unstable"),
            ("98.01", "disconnected"),
            ("100", "disconnected"),
        )
        for loss, expected in cases:
            with self.subTest(loss=loss):
                result = self.evaluate_router(loss=loss)
                self.assertEqual(result["ping_status"], expected)

    def test_zero_loss_and_successful_ping_are_healthy(self):
        result = self.evaluate_router()

        self.assertEqual(result["status"], "healthy")
        self.assertEqual(result["ping_status"], "available")

    def test_successful_ping_without_snmp_is_healthy(self):
        result = self.evaluate_router(include_snmp=False)

        self.assertEqual(result["status"], "healthy")
        self.assertEqual(result["ping_status"], "available")
        self.assertEqual(result["snmp_status"], "unknown")
        self.assertEqual(len(result["unknowns"]), 1)

    def test_full_packet_loss_confirms_disconnected(self):
        result = self.evaluate_router(ping="0", loss="100")

        self.assertEqual(result["status"], "disconnected")
        self.assertEqual(result["ping_status"], "disconnected")

    def test_partial_packet_loss_is_unstable(self):
        result = self.evaluate_router(ping="1", loss="33.3333")
        self.assertEqual(result["ping_status"], "unstable")
        self.assertEqual(result["status"], "unstable")
        self.assertNotIn(
            "Mikrotik: ICMP ping", result["icmp_unknowns"]
        )

    def test_missing_loss_data_results_in_unknown(self):
        result = self.evaluator.evaluate(
            [item("Mikrotik: ICMP ping", item_id="ping")],
            [], {}, 180, 2
        )
        self.assertEqual(result["ping_status"], "unknown")
        self.assertEqual(result["status"], "unknown")
        self.assertIn(
            "Mikrotik: ICMP loss", result["icmp_unknowns"]
        )

    def test_fresh_loss_sample_is_authoritative_independent_of_ping_clock(self):
        result = self.evaluate_router(
            ping_clock=NOW - 500,
            loss_clock=NOW,
            ping_state="1"
        )
        self.assertEqual(result["ping_status"], "available")
        self.assertEqual(result["status"], "healthy")

    def test_stale_loss_data_results_in_unknown(self):
        result = self.evaluate_router(loss_clock=NOW - 181)
        self.assertEqual(result["ping_status"], "unknown")
        self.assertEqual(result["status"], "unknown")
        self.assertIn(
            "Mikrotik: ICMP loss", result["icmp_unknowns"]
        )

    def test_full_loss_is_disconnected_even_if_ping_succeeded(self):
        result = self.evaluate_router(ping="1", loss="100")
        self.assertEqual(result["ping_status"], "disconnected")
        self.assertEqual(result["status"], "disconnected")

    def test_invalid_loss_value_results_in_unknown(self):
        result = self.evaluate_router(ping="1", loss="150")
        self.assertEqual(result["ping_status"], "unknown")
        self.assertEqual(result["status"], "unknown")
        self.assertIn(
            "Mikrotik: ICMP loss", result["icmp_unknowns"]
        )

    def test_failed_ping_without_loss_data_is_unknown(self):
        result = self.evaluator.evaluate(
            [item("Mikrotik: ICMP ping", "0", item_id="ping")],
            [], {}, 180, 2
        )
        self.assertEqual(result["ping_status"], "unknown")
        self.assertEqual(result["status"], "unknown")

    def test_zero_loss_is_connected_even_if_ping_value_is_zero(self):
        result = self.evaluate_router(ping="0", loss="0")
        self.assertEqual(result["ping_status"], "available")
        self.assertEqual(result["status"], "healthy")

    def test_severe_tag_remains_until_four_identical_recovery_samples(self):
        history = [
            {"clock": 100 + index * 60, "value": value}
            for index, value in enumerate(["0", "100", "0", "100", "0"])
        ]

        def evaluate_at(clock):
            latest = history[-1]
            self.repo.get_history.return_value = list(reversed(history[-5:]))
            return self.evaluator._severe_network_instability(
                {
                    "itemid": "loss",
                    "lastclock": str(latest["clock"]),
                    "lastvalue": latest["value"],
                },
                180,
                clock,
            )

        self.assertTrue(evaluate_at(340)["severe"])

        for clock in (400, 460, 520):
            history.append({"clock": clock, "value": "0"})
            self.assertTrue(evaluate_at(clock)["severe"])

        history.append({"clock": 580, "value": "0"})
        self.assertFalse(evaluate_at(580)["severe"])

    def test_severe_recovery_counter_resets_when_ping_state_changes(self):
        history = [
            {"clock": 100 + index * 60, "value": value}
            for index, value in enumerate(["0", "100", "0", "100", "0"])
        ]

        def evaluate_at(clock):
            latest = history[-1]
            self.repo.get_history.return_value = list(reversed(history[-5:]))
            return self.evaluator._severe_network_instability(
                {
                    "itemid": "loss",
                    "lastclock": str(latest["clock"]),
                    "lastvalue": latest["value"],
                },
                180,
                clock,
            )

        self.assertTrue(evaluate_at(340)["severe"])

        for clock, value in (
            (400, "0"),
            (460, "0"),
            (520, "10"),
            (580, "0"),
            (640, "0"),
            (700, "0"),
        ):
            history.append({"clock": clock, "value": value})
            self.assertTrue(evaluate_at(clock)["severe"])

        history.append({"clock": 760, "value": "0"})
        self.assertFalse(evaluate_at(760)["severe"])

    def test_nvr_failed_http_is_problem(self):
        items = [
            item("NVR: ICMP ping"),
            item("NVR: HTTP service status", "0"),
            item("NVR: RTSP service status"),
        ]
        result, problems = NVREvaluator().evaluate(
            items, [], {}, 180, 2
        )
        self.assertEqual(result["status"], "problem")
        self.assertEqual(len(problems), 1)

    def test_camera_group_healthy_when_minimum_met(self):
        items = []
        for number in range(1, 4):
            items.extend([
                item("Camera %d: ICMP ping" % number),
                item(
                    "Camera %d: Snapshot availability (Worker)" % number
                ),
            ])
        result, _ = CameraEvaluator().evaluate(
            items, {"count": 3, "minimum_healthy": 3}, 180, 2
        )
        self.assertEqual(result["status"], "healthy")
        self.assertEqual(result["healthy"], 3)

    def test_fresh_worker_snapshot_is_preferred_over_external(self):
        items = []
        for number in range(1, 4):
            items.extend([
                item("Camera %d: ICMP ping" % number),
                item(
                    "Camera %d: Snapshot availability" % number,
                    "0",
                ),
                item(
                    "Camera %d: Snapshot availability (Worker)" % number,
                    "1",
                ),
            ])

        result, _ = CameraEvaluator().evaluate(
            items, {"count": 3, "minimum_healthy": 3}, 360, 2
        )
        self.assertEqual(result["status"], "healthy")
        self.assertEqual(result["healthy"], 3)

    def test_stale_worker_snapshot_is_unknown_even_if_external_is_healthy(self):
        items = []
        for number in range(1, 4):
            items.extend([
                item("Camera %d: ICMP ping" % number),
                item(
                    "Camera %d: Snapshot availability" % number,
                    "1",
                ),
                item(
                    "Camera %d: Snapshot availability (Worker)" % number,
                    "1",
                    clock=NOW - 500,
                ),
            ])

        result, _ = CameraEvaluator().evaluate(
            items, {"count": 3, "minimum_healthy": 3}, 360, 2
        )
        self.assertEqual(result["status"], "unknown")
        self.assertEqual(result["unknown"], 3)
        self.assertEqual(result["healthy"], 0)

    def test_stale_worker_and_external_snapshot_remain_unknown(self):
        items = []
        for number in range(1, 4):
            items.extend([
                item("Camera %d: ICMP ping" % number),
                item(
                    "Camera %d: Snapshot availability" % number,
                    "1",
                    clock=NOW - 500,
                ),
                item(
                    "Camera %d: Snapshot availability (Worker)" % number,
                    "1",
                    clock=NOW - 500,
                ),
            ])

        result, _ = CameraEvaluator().evaluate(
            items, {"count": 3, "minimum_healthy": 3}, 360, 2
        )
        self.assertEqual(result["status"], "unknown")
        self.assertEqual(result["unknown"], 3)

    def test_camera_group_problem_when_minimum_impossible(self):
        items = []
        for number in range(1, 4):
            items.extend([
                item("Camera %d: ICMP ping" % number, "0"),
                item("Camera %d: Snapshot availability" % number, "1"),
            ])

        result, _ = CameraEvaluator().evaluate(
            items, {"count": 3, "minimum_healthy": 3}, 180, 2
        )
        self.assertEqual(result["status"], "problem")
        self.assertEqual(result["failed"], 3)
        self.assertEqual(result["unknown"], 0)

    def test_wifi_problem_is_reported(self):
        result, problems = WiFiEvaluator().evaluate(
            [item("Interface wifi1(): Operational status", "0")],
            {"wifi": {"enabled": True, "interface_name": "wifi1",
                      "interface_status_affects_health": False}},
            180, 2
        )
        self.assertEqual(result["status"], "problem")
        self.assertFalse(result["affects_health"])
        self.assertEqual(len(problems), 1)


class HealthSenderTests(unittest.TestCase):
    def test_sends_four_values(self):
        runner = Mock(return_value=Mock(
            returncode=0, stdout="processed: 1; failed: 0", stderr=""
        ))
        sender = HealthSender(runner=runner)
        values = sender.send_vehicle_health("1050", {
            "status": "healthy", "problems": [], "unknowns": [],
        })
        self.assertEqual(values["vehicle.health.status"], 0)
        self.assertEqual(runner.call_count, 4)

    def test_rejects_unknown_status(self):
        sender = HealthSender(runner=Mock())
        with self.assertRaises(ValueError):
            sender.send_vehicle_health("1050", {"status": "invalid"})


if __name__ == "__main__":
    unittest.main()
