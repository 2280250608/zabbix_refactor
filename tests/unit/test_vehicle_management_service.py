# -*- coding: utf-8 -*-

import unittest
from types import SimpleNamespace
from unittest.mock import Mock

from application.vehicles.management_service import VehicleManagementService


class VehicleManagementServiceTests(unittest.TestCase):

    def setUp(self):
        self.hosts = Mock()
        self.fleet = Mock()
        self.provisioning = Mock()

        self.service = VehicleManagementService(
            host_repository=self.hosts,
            fleet_service=self.fleet,
            provisioning_service=self.provisioning,
        )

    def test_list_includes_active_and_disabled_hosts(self):
        self.hosts.get_vehicle_hosts.return_value = [
            {
                "host": "1002",
                "hostid": "101",
                "name": "Vehicle 1002",
                "status": "0",
            },
            {
                "host": "1003",
                "hostid": "102",
                "name": "Vehicle 1003",
                "status": "1",
            },
        ]

        result = self.service.list_vehicles()

        self.assertEqual(result["count"], 2)
        self.assertTrue(result["vehicles"][0]["enabled"])
        self.assertFalse(result["vehicles"][1]["enabled"])
        self.assertEqual(
            [row["vehicle_id"] for row in result["vehicles"]],
            ["1002", "1003"],
        )
        self.fleet.get_vehicle.assert_not_called()

    def test_report_excludes_disabled_without_health_evaluation(self):
        self.hosts.get_vehicle_hosts.return_value = [
            {
                "host": "1002",
                "hostid": "101",
                "name": "Vehicle 1002",
                "status": "0",
            },
            {
                "host": "1003",
                "hostid": "102",
                "name": "Vehicle 1003",
                "status": "1",
            },
        ]
        self.fleet.get_vehicle.return_value = {
            "vehicle_id": "1002",
            "health": {"status": "healthy"},
            "problems_count": 0,
            "unknowns_count": 0,
            "disconnected_count": 0,
        }

        result = self.service.get_vehicle_report()

        self.assertEqual(result["count"], 1)
        self.assertEqual(result["rows"][0]["vehicle_id"], "1002")
        self.assertTrue(result["rows"][0]["enabled"])
        self.fleet.get_vehicle.assert_called_once_with("1002")

    def test_existing_host_adds_membership_without_provisioning(self):
        self.hosts.get_by_name.return_value = {
            "hostid": "101",
            "host": "1050",
            "name": "Vehicle 1050",
            "status": "0",
        }
        self.hosts.add_vehicle_group_membership.return_value = {
            "changed": True,
        }

        result = self.service.add_vehicle("1050")

        self.assertTrue(result["success"])
        self.assertEqual(result["mode"], "existing_host")
        self.hosts.add_vehicle_group_membership.assert_called_once_with("1050")
        self.provisioning.provision_vehicle.assert_not_called()

    def test_new_host_provisioning_does_not_add_membership_twice(self):
        self.hosts.get_by_name.return_value = None
        self.provisioning.provision_vehicle.return_value = SimpleNamespace(
            success=True,
            host_id="501",
            stages={"host": "completed"},
        )
 
        result = self.service.add_vehicle("1050")

        self.assertTrue(result["success"])
        self.assertEqual(result["mode"], "new_host")
        self.provisioning.provision_vehicle.assert_called_once_with("1050")
        self.hosts.add_vehicle_group_membership.assert_not_called()
        self.assertNotIn("membership_changed", result)

    def test_failed_provisioning_does_not_add_membership(self):
        self.hosts.get_by_name.return_value = None
        self.provisioning.provision_vehicle.return_value = SimpleNamespace(
            success=False,
            host_id=None,
            failed_stage="preflight",
            error="configuration incomplete",
            stages={},
        )

        result = self.service.add_vehicle("1050")

        self.assertFalse(result["success"])
        self.assertEqual(result["failed_stage"], "preflight")
        self.hosts.add_vehicle_group_membership.assert_not_called()

    def test_remove_only_removes_fleet_membership(self):
        self.hosts.remove_vehicle_group_membership.return_value = {
            "host_id": "101",
            "changed": True,
        }

        result = self.service.remove_vehicle("1050")

        self.assertTrue(result["success"])
        self.assertEqual(result["vehicle_id"], "1050")
        self.hosts.remove_vehicle_group_membership.assert_called_once_with(
            "1050"
        )

    def test_invalid_vehicle_id_is_rejected_before_repository_access(self):
        with self.assertRaises(ValueError):
            self.service.add_vehicle("abc")

        self.hosts.get_by_name.assert_not_called()
        self.provisioning.provision_vehicle.assert_not_called()


if __name__ == "__main__":
    unittest.main()
