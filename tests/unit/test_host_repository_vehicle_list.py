"""
مسئولیت: آزمون دریافت فهرست خودروهای فعال از Zabbix.
وظایف: بررسی گروه، فیلتر Hostهای فعال و حذف نام‌های غیرعددی.
وابستگی‌ها: unittest و HostRepository.
محدودیت: تمام پاسخ‌های Zabbix ساختگی هستند.
"""

import unittest

from application.provisioning.tracker import ProvisioningTracker
from infrastructure.zabbix.exceptions import ZabbixConnectionError
from infrastructure.zabbix.repositories.host_repository import HostRepository


class FakeClient:
    def __init__(self):
        self.config = {"zabbix": {"host_group": "vehicles"}}
        self.calls = []

    def api_call(self, method, params):
        self.calls.append((method, params))

        if method == "hostgroup.get":
            return [{"groupid": "20", "name": "vehicles"}]

        if method == "host.get":
            return [
                {
                    "hostid": "1050",
                    "host": "1050",
                    "name": "Vehicle 1050",
                    "status": "0",
                },
                {
                    "hostid": "1002",
                    "host": "1002",
                    "name": "Vehicle 1002",
                    "status": "0",
                },
                {
                    "hostid": "1003",
                    "host": "1003",
                    "name": "Vehicle 1003",
                    "status": "1",
                },
                {
                    "hostid": "1",
                    "host": "Zabbix server",
                    "name": "Zabbix server",
                    "status": "0",
                },
                {
                    "hostid": "1007",
                    "host": "1007",
                    "name": "Vehicle 1007",
                    "status": "0",
                },
                {
                    "hostid": "1002",
                    "host": "1002",
                    "name": "Vehicle 1002",
                    "status": "0",
                },
            ]

        raise AssertionError("Unexpected API method: " + method)


class HostRepositoryVehicleListTests(unittest.TestCase):
    def test_returns_only_active_numeric_hosts_sorted(self):
        client = FakeClient()
        repository = HostRepository(client=client)

        result = repository.get_active_vehicle_ids()

        self.assertEqual(result, ["1002", "1007", "1050"])
        self.assertEqual(
            [call[0] for call in client.calls],
            ["hostgroup.get", "host.get"],
        )
        self.assertEqual(
            client.calls[1][1]["groupids"],
            ["20"],
        )

    def test_returns_complete_active_vehicle_hosts(self):
        client = FakeClient()
        repository = HostRepository(client=client)

        result = repository.get_active_vehicle_hosts()

        self.assertEqual(
            [host["host"] for host in result],
            ["1002", "1007", "1050"],
        )
        self.assertEqual(
            result[0],
            {
                "hostid": "1002",
                "host": "1002",
                "name": "Vehicle 1002",
                "status": "0",
            },
        )

    def test_missing_group_configuration_is_rejected(self):
        client = FakeClient()
        client.config = {"zabbix": {}}
        repository = HostRepository(client=client)

        with self.assertRaises(RuntimeError):
            repository.get_active_vehicle_ids()


class MembershipFakeClient:
    def __init__(self, responses):
        self.config = {"zabbix": {"host_group": "vehicles"}}
        self.responses = list(responses)
        self.calls = []

    def api_call(self, method, params):
        self.calls.append((method, params))
        if not self.responses:
            raise AssertionError("Unexpected Zabbix API call: " + method)

        response = self.responses.pop(0)
        if isinstance(response, Exception):
            raise response
        return response


class HostRepositoryVehicleMembershipTests(unittest.TestCase):
    def make_host(self, groups):
        return {
            "hostid": "10500",
            "host": "1050",
            "name": "Vehicle 1050",
            "status": "0",
            "groups": groups,
            "tags": [],
        }

    def test_vehicle_list_includes_disabled_numeric_hosts(self):
        client = FakeClient()
        repository = HostRepository(client=client)

        result = repository.get_vehicle_hosts()

        self.assertEqual(
            [host["host"] for host in result],
            ["1002", "1003", "1007", "1050"],
        )
        self.assertEqual(
            [host["status"] for host in result],
            ["0", "1", "0", "0"],
        )

    def test_add_membership_preserves_existing_groups(self):
        client = MembershipFakeClient([
            [self.make_host([
                {"groupid": "7", "name": "Other"},
                {"groupid": "9", "name": "Another"},
            ])],
            [{"groupid": "20", "name": "vehicles"}],
            {"hostids": ["10500"]},
        ])
        repository = HostRepository(client=client)

        result = repository.add_vehicle_group_membership("1050")

        self.assertTrue(result["changed"])
        self.assertEqual(result["host_id"], "10500")
        self.assertEqual(
            [call[0] for call in client.calls],
            ["host.get", "hostgroup.get", "host.update"],
        )
        self.assertEqual(
            client.calls[2][1]["groups"],
            [
                {"groupid": "7"},
                {"groupid": "9"},
                {"groupid": "20"},
            ],
        )

    def test_add_existing_membership_is_idempotent(self):
        client = MembershipFakeClient([
            [self.make_host([
                {"groupid": "7", "name": "Other"},
                {"groupid": "20", "name": "vehicles"},
            ])],
            [{"groupid": "20", "name": "vehicles"}],
        ])
        repository = HostRepository(client=client)

        result = repository.add_vehicle_group_membership("1050")

        self.assertFalse(result["changed"])
        self.assertEqual(
            [call[0] for call in client.calls],
            ["host.get", "hostgroup.get"],
        )

    def test_add_membership_rejects_staging_host(self):
        client = MembershipFakeClient([
            [self.make_host([
                {"groupid": "99", "name": "Fleet Provisioning"},
            ])],
        ])
        repository = HostRepository(client=client)

        with self.assertRaisesRegex(RuntimeError, "manual recovery"):
            repository.add_vehicle_group_membership("1050")

        self.assertEqual(
            [call[0] for call in client.calls],
            ["host.get"],
        )

    def test_add_membership_rejects_provisioning_marker(self):
        host = self.make_host([{"groupid": "7", "name": "Other"}])
        host["tags"] = [{
            "tag": "fleet_provisioning_run",
            "value": "some-run",
        }]
        client = MembershipFakeClient([[host]])
        repository = HostRepository(client=client)

        with self.assertRaisesRegex(RuntimeError, "manual recovery"):
            repository.add_vehicle_group_membership("1050")

        self.assertEqual(
            [call[0] for call in client.calls],
            ["host.get"],
        )

    def test_remove_membership_preserves_other_groups(self):
        client = MembershipFakeClient([
            [self.make_host([
                {"groupid": "7", "name": "Other"},
                {"groupid": "20", "name": "vehicles"},
                {"groupid": "9", "name": "Another"},
            ])],
            [{"groupid": "20", "name": "vehicles"}],
            [],
            {"groupids": ["30"]},
            [{"groupid": "30", "name": "Fleet Removed"}],
            {"hostids": ["10500"]},
        ])
        repository = HostRepository(client=client)

        result = repository.remove_vehicle_group_membership("1050")

        self.assertTrue(result["changed"])
        self.assertEqual(
            [call[0] for call in client.calls],
            [
                "host.get",
                "hostgroup.get",
                "hostgroup.get",
                "hostgroup.create",
                "hostgroup.get",
                "host.update",
            ],
        )
        self.assertEqual(
            client.calls[5][1]["groups"],
            [
                {"groupid": "7"},
                {"groupid": "9"},
                {"groupid": "30"},
            ],
        )

    def test_remove_last_fleet_group_transfers_host_to_removed_group(self):
        client = MembershipFakeClient([
            [self.make_host([
                {"groupid": "20", "name": "vehicles"},
            ])],
            [{"groupid": "20", "name": "vehicles"}],
            [],
            {"groupids": ["30"]},
            [{"groupid": "30", "name": "Fleet Removed"}],
            {"hostids": ["10500"]},
        ])
        repository = HostRepository(client=client)

        result = repository.remove_vehicle_group_membership("1050")

        self.assertTrue(result["changed"])
        self.assertEqual(
            client.calls[5][1]["groups"],
            [{"groupid": "30"}],
        )
        self.assertEqual(
            client.calls[5][1]["hostid"],
            "10500",
        )

    def test_missing_host_is_rejected_without_group_update(self):
        client = MembershipFakeClient([[]])
        repository = HostRepository(client=client)

        with self.assertRaises(RuntimeError):
            repository.add_vehicle_group_membership("1050")

        self.assertEqual(
            [call[0] for call in client.calls],
            ["host.get"],
        )

    def test_non_numeric_vehicle_id_is_rejected_before_api_call(self):
        client = MembershipFakeClient([])
        repository = HostRepository(client=client)

        with self.assertRaises(ValueError):
            repository.add_vehicle_group_membership("car-1050")

        self.assertEqual(client.calls, [])




class HostRepositoryRollbackVerificationTests(unittest.TestCase):
    RUN_ID = "12345678-1234-5678-1234-567812345678"
    HOST_ID = "10500"
    VEHICLE_ID = "1050"
    STAGING_GROUP_ID = "99"

    def make_host(self, status="1", groups=None, tags=None, host_id=None):
        return {
            "hostid": host_id or self.HOST_ID,
            "host": self.VEHICLE_ID,
            "name": "Vehicle 1050",
            "status": status,
            "groups": groups if groups is not None else [
                {"groupid": self.STAGING_GROUP_ID, "name": "Fleet Provisioning"}
            ],
            "tags": tags if tags is not None else [
                {"tag": "fleet_provisioning_run", "value": self.RUN_ID}
            ],
        }

    def make_repository(self, host_response, group_response=None):
        responses = [host_response]
        if group_response is not None:
            responses.append(group_response)

        client = MembershipFakeClient(responses)
        return HostRepository(client=client), client

    def test_accepts_exact_disabled_staged_host(self):
        host = self.make_host()
        repository, client = self.make_repository(
            [host],
            [{"groupid": self.STAGING_GROUP_ID, "name": "Fleet Provisioning"}],
        )

        result = repository.verify_staged_host_for_rollback(
            self.VEHICLE_ID, self.HOST_ID, self.RUN_ID
        )

        self.assertTrue(result["verified"])
        self.assertEqual(result["host_id"], self.HOST_ID)
        self.assertEqual(result["run_id"], self.RUN_ID)
        self.assertEqual(result["status"], "disabled")
        self.assertEqual(result["staging_group_id"], self.STAGING_GROUP_ID)
        self.assertEqual(
            [call[0] for call in client.calls],
            ["host.get", "hostgroup.get"],
        )
        self.assertEqual(
            client.calls[0][1]["filter"],
            {"host": [self.VEHICLE_ID]},
        )

    def test_rejects_missing_host(self):
        repository, client = self.make_repository([])

        with self.assertRaisesRegex(RuntimeError, "ownership"):
            repository.verify_staged_host_for_rollback(
                self.VEHICLE_ID, self.HOST_ID, self.RUN_ID
            )

        self.assertEqual([call[0] for call in client.calls], ["host.get"])

    def test_rejects_multiple_hosts(self):
        host = self.make_host()
        repository, client = self.make_repository([host, dict(host)])

        with self.assertRaisesRegex(RuntimeError, "Multiple Hosts"):
            repository.verify_staged_host_for_rollback(
                self.VEHICLE_ID, self.HOST_ID, self.RUN_ID
            )

        self.assertEqual([call[0] for call in client.calls], ["host.get"])

    def test_rejects_host_id_mismatch(self):
        host = self.make_host(host_id="99999")
        repository, client = self.make_repository([host])

        with self.assertRaisesRegex(RuntimeError, "Host ID"):
            repository.verify_staged_host_for_rollback(
                self.VEHICLE_ID, self.HOST_ID, self.RUN_ID
            )

        self.assertEqual([call[0] for call in client.calls], ["host.get"])

    def test_rejects_enabled_host(self):
        host = self.make_host(status="0")
        repository, client = self.make_repository([host])

        with self.assertRaisesRegex(RuntimeError, "not disabled"):
            repository.verify_staged_host_for_rollback(
                self.VEHICLE_ID, self.HOST_ID, self.RUN_ID
            )

        self.assertEqual([call[0] for call in client.calls], ["host.get"])

    def test_rejects_missing_or_wrong_marker(self):
        cases = [
            [],
            [{"tag": "fleet_provisioning_run", "value": "different-run"}],
        ]

        for tags in cases:
            with self.subTest(tags=tags):
                host = self.make_host(tags=tags)
                repository, client = self.make_repository([host])

                with self.assertRaisesRegex(RuntimeError, "ownership"):
                    repository.verify_staged_host_for_rollback(
                        self.VEHICLE_ID, self.HOST_ID, self.RUN_ID
                    )

                self.assertEqual(
                    [call[0] for call in client.calls],
                    ["host.get"],
                )

    def test_rejects_duplicate_exact_markers(self):
        marker = {"tag": "fleet_provisioning_run", "value": self.RUN_ID}
        host = self.make_host(tags=[dict(marker), dict(marker)])
        repository, client = self.make_repository([host])

        with self.assertRaisesRegex(RuntimeError, "ownership"):
            repository.verify_staged_host_for_rollback(
                self.VEHICLE_ID, self.HOST_ID, self.RUN_ID
            )

        self.assertEqual([call[0] for call in client.calls], ["host.get"])

    def test_rejects_additional_provisioning_marker(self):
        host = self.make_host(tags=[
            {"tag": "fleet_provisioning_run", "value": self.RUN_ID},
            {"tag": "fleet_provisioning_run", "value": "another-run"},
        ])
        repository, client = self.make_repository(
            [host],
            [{"groupid": self.STAGING_GROUP_ID, "name": "Fleet Provisioning"}],
        )

        with self.assertRaisesRegex(RuntimeError, "not exclusive and exact"):
            repository.verify_staged_host_for_rollback(
                self.VEHICLE_ID, self.HOST_ID, self.RUN_ID
            )

        self.assertEqual(
            [call[0] for call in client.calls],
            ["host.get"],
        )

    def test_rejects_host_in_vehicles_group(self):
        host = self.make_host(groups=[
            {"groupid": "20", "name": "vehicles"},
        ])
        repository, client = self.make_repository(
            [host],
            [{"groupid": self.STAGING_GROUP_ID, "name": "Fleet Provisioning"}],
        )

        with self.assertRaisesRegex(RuntimeError, "exclusively"):
            repository.verify_staged_host_for_rollback(
                self.VEHICLE_ID, self.HOST_ID, self.RUN_ID
            )

        self.assertEqual(
            [call[0] for call in client.calls],
            ["host.get", "hostgroup.get"],
        )

    def test_rejects_host_with_additional_group(self):
        host = self.make_host(groups=[
            {"groupid": self.STAGING_GROUP_ID, "name": "Fleet Provisioning"},
            {"groupid": "20", "name": "vehicles"},
        ])
        repository, client = self.make_repository(
            [host],
            [{"groupid": self.STAGING_GROUP_ID, "name": "Fleet Provisioning"}],
        )

        with self.assertRaisesRegex(RuntimeError, "exclusively"):
            repository.verify_staged_host_for_rollback(
                self.VEHICLE_ID, self.HOST_ID, self.RUN_ID
            )

        self.assertEqual(
            [call[0] for call in client.calls],
            ["host.get", "hostgroup.get"],
        )

    def test_rejects_invalid_run_uuid_without_api_calls(self):
        repository, client = self.make_repository([])

        with self.assertRaisesRegex(ValueError, "valid UUID"):
            repository.verify_staged_host_for_rollback(
                self.VEHICLE_ID, self.HOST_ID, "not-a-uuid"
            )

        self.assertEqual(client.calls, [])


class InterfaceFakeClient:
    def __init__(self, responses):
        self.config = {"zabbix": {"host_group": "vehicles"}}
        self.responses = list(responses)
        self.calls = []

    def api_call(self, method, params):
        self.calls.append((method, params))
        response = self.responses.pop(0)
        if isinstance(response, Exception):
            raise response
        return response


class HostRepositoryAgentInterfaceTests(unittest.TestCase):
    HOST_ID = "10648"
    IP = "192.168.150.205"

    def make_interface(self, interface_id="901"):
        return {
            "interfaceid": interface_id,
            "hostid": self.HOST_ID,
            "type": "1",
            "useip": "1",
            "ip": self.IP,
            "dns": "",
            "port": "10050",
            "main": "0",
        }

    def test_reuses_exact_existing_interface_without_tracking(self):
        client = InterfaceFakeClient([[self.make_interface()]])
        repository = HostRepository(client=client)
        tracker = ProvisioningTracker()

        result = repository.get_or_create_agent_interface(
            self.HOST_ID, self.IP, tracker=tracker
        )

        self.assertEqual(result, "901")
        self.assertEqual(len(client.calls), 1)
        self.assertEqual(tracker.created_resources(), [])

    def test_creates_and_registers_confirmed_interface(self):
        client = InterfaceFakeClient([
            [],
            {"interfaceids": ["902"]},
        ])
        repository = HostRepository(client=client)
        tracker = ProvisioningTracker()

        result = repository.get_or_create_agent_interface(
            self.HOST_ID, self.IP, tracker=tracker
        )

        self.assertEqual(result, "902")
        self.assertEqual(
            tracker.created_resources(),
            [{"type": "interface", "id": "902"}],
        )
        self.assertEqual(
            [call[0] for call in client.calls],
            ["hostinterface.get", "hostinterface.create"],
        )

    def test_timeout_with_matching_interface_requires_manual_review(self):
        client = InterfaceFakeClient([
            [],
            ZabbixConnectionError("timeout"),
            [self.make_interface("903")],
        ])
        repository = HostRepository(client=client)
        tracker = ProvisioningTracker()

        with self.assertRaisesRegex(RuntimeError, "Manual review required"):
            repository.get_or_create_agent_interface(
                self.HOST_ID, self.IP, tracker=tracker
            )

        self.assertTrue(tracker.requires_manual_review)
        self.assertEqual(tracker.created_resources(), [])
        self.assertEqual(
            [call[0] for call in client.calls],
            [
                "hostinterface.get",
                "hostinterface.create",
                "hostinterface.get",
            ],
        )

    def test_timeout_without_matching_interface_requires_manual_review(self):
        client = InterfaceFakeClient([
            [],
            ZabbixConnectionError("timeout"),
            [],
        ])
        repository = HostRepository(client=client)
        tracker = ProvisioningTracker()

        with self.assertRaisesRegex(RuntimeError, "Manual review required"):
            repository.get_or_create_agent_interface(
                self.HOST_ID, self.IP, tracker=tracker
            )

        self.assertTrue(tracker.requires_manual_review)
        self.assertEqual(tracker.created_resources(), [])

    def test_ambiguous_create_response_is_requeried_and_not_registered(self):
        client = InterfaceFakeClient([
            [],
            {"interfaceids": ["904", "905"]},
            [],
        ])
        repository = HostRepository(client=client)
        tracker = ProvisioningTracker()

        with self.assertRaisesRegex(RuntimeError, "Manual review required"):
            repository.get_or_create_agent_interface(
                self.HOST_ID, self.IP, tracker=tracker
            )

        self.assertTrue(tracker.requires_manual_review)
        self.assertEqual(tracker.created_resources(), [])
        self.assertEqual(
            [call[0] for call in client.calls],
            [
                "hostinterface.get",
                "hostinterface.create",
                "hostinterface.get",
            ],
        )

    def test_rejects_multiple_matching_existing_interfaces(self):
        client = InterfaceFakeClient([
            [self.make_interface("906"), self.make_interface("907")]
        ])
        repository = HostRepository(client=client)

        with self.assertRaisesRegex(RuntimeError, "Multiple matching"):
            repository.get_or_create_agent_interface(
                self.HOST_ID, self.IP
            )

        self.assertEqual(
            [call[0] for call in client.calls],
            ["hostinterface.get"],
        )


if __name__ == "__main__":
    unittest.main()
