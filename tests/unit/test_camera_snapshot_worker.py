"""
آزمون مستقل Camera Snapshot Worker.
هیچ ارتباط واقعی با Zabbix، دوربین یا zabbix_sender برقرار نمی‌شود.
"""

import logging
import unittest
from unittest.mock import Mock

from workers.camera_snapshot.worker import CameraSnapshotWorker


class CameraSnapshotWorkerTests(unittest.TestCase):

    def make_worker(self, router_status):
        worker = CameraSnapshotWorker.__new__(CameraSnapshotWorker)

        worker.logger = logging.getLogger(
            "test.camera_snapshot.worker"
        )
        worker.max_workers = 3
        worker.history = "7d"

        worker.host_repository = Mock()
        worker.host_repository.get_active_vehicle_hosts.return_value = [
            {
                "host": "1002",
                "hostid": "10649",
                "name": "Vehicle 1002",
            }
        ]

        worker.item_repository = Mock()
        worker.item_repository.ensure_trapper_item.side_effect = [
            ("501", "camera_snapshot_available[192.168.102.208]"),
            ("502", "camera_snapshot_available[192.168.102.209]"),
            ("503", "camera_snapshot_available[192.168.102.210]"),
        ]

        worker.health_repository = Mock()
        worker.health_repository.get_host_items.return_value = []

        worker.health_config = {
            "health": {
                "data_timeout": 180,
                "problem_severity_threshold": 2,
            },
            "equipment_rules": {
                "router": {
                    "enabled": True,
                    "required": True,
                    "data_timeout": 180,
                }
            },
        }

        worker.router_evaluator = Mock()
        worker.router_evaluator.evaluate.return_value = {
            "status": router_status
        }

        worker.sender = Mock()
        worker._snapshot_available = Mock(return_value=1)

        return worker

    def test_confirmed_disconnected_router_skips_all_camera_requests(self):
        worker = self.make_worker("disconnected")

        results = worker.run_once()

        self.assertEqual(
            worker.host_repository.get_active_vehicle_hosts.call_count,
            1,
        )
        self.assertEqual(
            worker.health_repository.get_host_items.call_count,
            1,
        )
        self.assertEqual(
            worker.item_repository.ensure_trapper_item.call_count,
            3,
        )

        worker._snapshot_available.assert_not_called()
        worker.sender.send_value.assert_not_called()

        self.assertEqual(len(results), 1)
        self.assertEqual(results[0]["vehicle_id"], "1002")
        self.assertEqual(results[0]["status"], "skipped")
        self.assertEqual(
            results[0]["reason"],
            "router_disconnected",
        )

    def test_healthy_router_checks_and_sends_all_cameras(self):
        worker = self.make_worker("healthy")

        results = worker.run_once()

        self.assertEqual(worker._snapshot_available.call_count, 3)
        self.assertEqual(worker.sender.send_value.call_count, 3)
        self.assertEqual(len(results), 3)
        self.assertTrue(
            all(result.get("value") == 1 for result in results)
        )

    def test_unknown_router_does_not_suppress_camera_checks(self):
        worker = self.make_worker("unknown")

        results = worker.run_once()

        self.assertEqual(worker._snapshot_available.call_count, 3)
        self.assertEqual(worker.sender.send_value.call_count, 3)
        self.assertEqual(len(results), 3)

    def test_router_evaluator_receives_existing_health_configuration(self):
        worker = self.make_worker("unknown")

        status = worker._router_status("10649")

        self.assertEqual(status, "unknown")
        worker.health_repository.get_host_items.assert_called_once_with(
            "10649"
        )

        args = worker.router_evaluator.evaluate.call_args[0]

        self.assertEqual(args[0], [])
        self.assertEqual(args[1], [])
        self.assertEqual(args[2]["enabled"], True)
        self.assertEqual(args[3], 180)
        self.assertEqual(args[4], 2)


if __name__ == "__main__":
    unittest.main()
