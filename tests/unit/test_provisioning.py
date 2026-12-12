"""
مسئولیت: آزمون واحد چرخه Provisioning خودرو.
وظایف:
- آزمون Repositoryهای Item و Trigger با Mock
- آزمون تطبیق و همگام‌سازی Triggerها
- آزمون ایجاد Health Trapper Item بدون Interface
- آزمون پیکربندی NVR و دوربین‌ها
- آزمون ترتیب مراحل و مدیریت خطا در Provisioning
وابستگی‌ها: unittest و unittest.mock و ماژول‌های داخلی پروژه.
محدودیت: هیچ ارتباط واقعی با Zabbix یا تجهیزات برقرار نمی‌کند.
"""

import unittest
from unittest.mock import Mock, call

from application.provisioning.triggers import TriggerService
from application.provisioning.health_items import (
    HealthItemService,
    HEALTH_ITEMS,
)
from application.provisioning.equipment_service import EquipmentService
from application.provisioning.service import VehicleProvisioningService
from application.provisioning.tracker import ProvisioningTracker
from infrastructure.zabbix.repositories.trigger_repository import (
    TriggerRepository,
)
from infrastructure.zabbix.repositories.item_repository import (
    ItemRepository,
)
from infrastructure.zabbix.exceptions import (
    ZabbixConnectionError,
    ZabbixResponseError,
)


VEHICLE = {
    "vehicle_id": "1050",
    "router_ip": "192.168.150.1",
    "nvr_ip": "192.168.150.205",
    "cameras": [
        "192.168.150.208",
        "192.168.150.209",
        "192.168.150.210",
    ],
}

TRIGGER_DEFINITIONS = [
    {
        "name": "NVR: Device unreachable",
        "expression": "last(/{host}/icmpping[{nvr_ip},{icmp_packets}])=0",
        "priority": 4,
        "status": 0,
    },
    {
        "name": "Camera 1: Unreachable",
        "expression": "last(/{host}/icmpping[{camera1_ip},{icmp_packets}])=0",
        "priority": 2,
        "status": 0,
    },
]


class FakeClient:
    def __init__(self, responses):
        self.responses = list(responses)
        self.calls = []

    def api_call(self, method, params):
        self.calls.append((method, params))
        response = self.responses.pop(0)

        if isinstance(response, Exception):
            raise response

        return response


class TriggerRepositoryTests(unittest.TestCase):

    def test_get_by_host_uses_expected_api_parameters(self):
        client = FakeClient([[]])
        repository = TriggerRepository(client=client)

        self.assertEqual(repository.get_by_host("10648"), [])

        method, params = client.calls[0]
        self.assertEqual(method, "trigger.get")
        self.assertEqual(params["hostids"], ["10648"])
        self.assertTrue(params["expandExpression"])
        self.assertIn("expression", params["output"])

    def test_create_returns_trigger_id(self):
        client = FakeClient([{"triggerids": ["501"]}])
        repository = TriggerRepository(client=client)

        result = repository.create(
            "Test trigger",
            "last(/1050/icmpping)=0",
            3,
            0,
        )

        self.assertEqual(result, "501")
        method, params = client.calls[0]
        self.assertEqual(method, "trigger.create")
        self.assertEqual(params["priority"], 3)
        self.assertEqual(params["status"], 0)

    def test_create_rejects_invalid_response(self):
        repository = TriggerRepository(
            client=FakeClient([{"triggerids": []}])
        )

        with self.assertRaises(ZabbixResponseError):
            repository.create("Test", "last(/1050/x)=0", 2, 0)

    def test_registers_confirmed_created_trigger(self):
        from application.provisioning.tracker import ProvisioningTracker

        client = FakeClient([{"triggerids": ["502"]}])
        tracker = ProvisioningTracker()
        repository = TriggerRepository(client=client)

        trigger_id = repository.create(
            "Test trigger", "last(/1050/x)=0", 3, 0,
            tracker=tracker, host_id="10648",
        )

        self.assertEqual(trigger_id, "502")
        self.assertEqual(
            tracker.created_resources(),
            [{"type": "trigger", "id": "502"}],
        )
        self.assertEqual(client.calls[0][1]["description"], "Test trigger")

    def test_ambiguous_trigger_timeout_requires_manual_review(self):
        from application.provisioning.tracker import ProvisioningTracker

        client = FakeClient([
            ZabbixConnectionError("timeout"),
            [{
                "triggerid": "503",
                "description": "Test trigger",
                "expression": "last(/1050/x)=0",
            }],
        ])
        tracker = ProvisioningTracker()
        repository = TriggerRepository(client=client)

        with self.assertRaisesRegex(RuntimeError, "Manual review required"):
            repository.create(
                "Test trigger", "last(/1050/x)=0", 3, 0,
                tracker=tracker, host_id="10648",
            )

        self.assertTrue(tracker.requires_manual_review)
        self.assertEqual(tracker.created_resources(), [])
        self.assertEqual(
            [call[0] for call in client.calls],
            ["trigger.create", "trigger.get"],
        )

    def test_ambiguous_trigger_without_match_requires_manual_review(self):
        from application.provisioning.tracker import ProvisioningTracker

        client = FakeClient([ZabbixConnectionError("timeout"), []])
        tracker = ProvisioningTracker()
        repository = TriggerRepository(client=client)

        with self.assertRaisesRegex(RuntimeError, "Manual review required"):
            repository.create(
                "Test trigger", "last(/1050/x)=0", 3, 0,
                tracker=tracker, host_id="10648",
            )

        self.assertTrue(tracker.requires_manual_review)
        self.assertEqual(tracker.created_resources(), [])

    def test_update_returns_trigger_id(self):
        client = FakeClient([{"triggerids": ["501"]}])
        repository = TriggerRepository(client=client)

        result = repository.update(
            "501",
            {"priority": 4},
        )

        self.assertEqual(result, "501")
        self.assertEqual(
            client.calls[0],
            ("trigger.update", {"triggerid": "501", "priority": 4}),
        )

    def test_update_rejects_invalid_response(self):
        repository = TriggerRepository(
            client=FakeClient([{}])
        )

        with self.assertRaises(ZabbixResponseError):
            repository.update("501", {"priority": 4})


class TriggerServiceTests(unittest.TestCase):

    def make_service(self, existing):
        repository = Mock()
        repository.get_by_host.return_value = existing

        service = TriggerService(
            repository=repository,
            definitions=TRIGGER_DEFINITIONS,
        )
        return service, repository

    def test_creates_missing_triggers(self):
        service, repository = self.make_service([])

        from application.provisioning.tracker import ProvisioningTracker
        tracker = ProvisioningTracker()
        result = service.configure("10648", VEHICLE, tracker=tracker)

        self.assertEqual(result, {
            "created": 2,
            "unchanged": 0,
            "updated": 0,
            "mismatched": 0,
            "total": 2,
        })
        self.assertEqual(repository.create.call_count, 2)
        for invocation in repository.create.call_args_list:
            self.assertIs(invocation.kwargs["tracker"], tracker)
            self.assertEqual(invocation.kwargs["host_id"], "10648")
        repository.update.assert_not_called()

    def test_unchanged_triggers_are_left_unchanged(self):
        existing = [
            {
                "triggerid": "1",
                "description": "NVR: Device unreachable",
                "expression": "last(/1050/icmpping[192.168.150.205,10])=0",
                "priority": "4",
                "status": "0",
            },
            {
                "triggerid": "2",
                "description": "Camera 1: Unreachable",
                "expression": "last(/1050/icmpping[192.168.150.208,10])=0",
                "priority": "2",
                "status": "0",
            },
        ]

        service, repository = self.make_service(existing)
        result = service.configure("10648", VEHICLE)

        self.assertEqual(result, {
            "created": 0,
            "unchanged": 2,
            "updated": 0,
            "mismatched": 0,
            "total": 2,
        })
        repository.create.assert_not_called()
        repository.update.assert_not_called()
    def test_changed_trigger_is_updated(self):
        existing = [
            {
                "triggerid": "1",
                "description": "NVR: Device unreachable",
                "expression": "max(/1050/icmpping[192.168.150.205],#3)=0",
                "priority": "3",
                "status": "0",
            },
        ]

        service, repository = self.make_service(existing)
        result = service.configure("10648", VEHICLE)

        self.assertEqual(result, {
            "created": 1,
            "unchanged": 0,
            "updated": 1,
            "mismatched": 0,
            "total": 2,
        })
        repository.update.assert_called_once_with(
            "1",
            {
                "expression": "last(/1050/icmpping[192.168.150.205,10])=0",
                "priority": 4,
            },
        )
        repository.create.assert_called_once()
    def test_duplicate_description_is_rejected_without_changes(self):
        existing = [
            {
                "triggerid": "1",
                "description": "NVR: Device unreachable",
                "expression": "old",
                "priority": "4",
                "status": "0",
            },
            {
                "triggerid": "2",
                "description": "NVR: Device unreachable",
                "expression": "old",
                "priority": "4",
                "status": "0",
            },
        ]

        service, repository = self.make_service(existing)

        with self.assertRaisesRegex(RuntimeError, "Duplicate Trigger description"):
            service.configure("10648", VEHICLE)

        repository.update.assert_not_called()
        repository.create.assert_not_called()

    def test_invalid_camera_count_is_rejected(self):
        service = TriggerService(
            repository=Mock(),
            definitions=TRIGGER_DEFINITIONS,
        )
        vehicle = dict(VEHICLE)
        vehicle["cameras"] = ["192.168.150.208"]

        with self.assertRaises(ValueError):
            service.configure("10648", vehicle)


class ItemRepositoryTrapperTests(unittest.TestCase):

    def test_creates_trapper_without_interface_id(self):
        client = FakeClient([
            [],
            {"itemids": ["701"]},
        ])
        repository = ItemRepository(client=client)

        item_id, created = repository.ensure_trapper_item(
            host_id="10648",
            name="Vehicle: Overall Health",
            key="vehicle.health.status",
        )

        self.assertEqual(item_id, "701")
        self.assertTrue(created)

        method, params = client.calls[1]
        self.assertEqual(method, "item.create")
        self.assertNotIn("interfaceid", params)
        self.assertEqual(params["type"], 2)
        self.assertEqual(params["value_type"], 3)
        self.assertEqual(params["history"], "30d")
        self.assertEqual(params["trends"], "365d")

    def test_reuses_compatible_trapper_item(self):
        client = FakeClient([[
            {
                "itemid": "701",
                "type": "2",
                "value_type": "3",
            }
        ]])
        repository = ItemRepository(client=client)

        item_id, created = repository.ensure_trapper_item(
            "10648",
            "Vehicle: Overall Health",
            "vehicle.health.status",
        )

        self.assertEqual(item_id, "701")
        self.assertFalse(created)
        self.assertEqual(len(client.calls), 1)

    def test_rejects_incompatible_item_type(self):
        client = FakeClient([[
            {
                "itemid": "701",
                "type": "0",
                "value_type": "3",
            }
        ]])
        repository = ItemRepository(client=client)

        with self.assertRaises(RuntimeError):
            repository.ensure_trapper_item(
                "10648",
                "Vehicle: Overall Health",
                "vehicle.health.status",
            )

    def test_rejects_incompatible_value_type(self):
        client = FakeClient([[
            {
                "itemid": "701",
                "type": "2",
                "value_type": "0",
            }
        ]])
        repository = ItemRepository(client=client)

        with self.assertRaises(RuntimeError):
            repository.ensure_trapper_item(
                "10648",
                "Vehicle: Overall Health",
                "vehicle.health.status",
            )

    def test_rejects_missing_creation_id(self):
        client = FakeClient([[], {"itemids": []}])
        repository = ItemRepository(client=client)

        with self.assertRaises(ZabbixResponseError):
            repository.ensure_trapper_item(
                "10648",
                "Vehicle: Overall Health",
                "vehicle.health.status",
            )


    def test_registers_confirmed_created_trapper_item(self):
        from application.provisioning.tracker import ProvisioningTracker

        client = FakeClient([[], {"itemids": ["702"]}])
        tracker = ProvisioningTracker()
        repository = ItemRepository(client=client)

        item_id, created = repository.ensure_trapper_item(
            "10648",
            "Vehicle: Overall Health",
            "vehicle.health.status",
            tracker=tracker,
        )

        self.assertEqual(item_id, "702")
        self.assertTrue(created)
        self.assertEqual(
            tracker.created_resources(),
            [{"type": "item", "id": "702"}],
        )

    def test_ambiguous_timeout_is_not_registered_and_requires_review(self):
        from application.provisioning.tracker import ProvisioningTracker

        client = FakeClient([
            [],
            ZabbixConnectionError("timeout"),
            [{
                "itemid": "703",
                "name": "Vehicle: Overall Health",
                "key_": "vehicle.health.status",
            }],
        ])
        tracker = ProvisioningTracker()
        repository = ItemRepository(client=client)

        with self.assertRaisesRegex(RuntimeError, "Manual review required"):
            repository.ensure_trapper_item(
                "10648",
                "Vehicle: Overall Health",
                "vehicle.health.status",
                tracker=tracker,
            )

        self.assertTrue(tracker.requires_manual_review)
        self.assertEqual(tracker.created_resources(), [])
        self.assertEqual(len(client.calls), 3)

    def test_ambiguous_timeout_without_matching_item_requires_review(self):
        from application.provisioning.tracker import ProvisioningTracker

        client = FakeClient([
            [],
            ZabbixConnectionError("timeout"),
            [],
        ])
        tracker = ProvisioningTracker()
        repository = ItemRepository(client=client)

        with self.assertRaisesRegex(RuntimeError, "Manual review required"):
            repository.ensure_trapper_item(
                "10648",
                "Vehicle: Overall Health",
                "vehicle.health.status",
                tracker=tracker,
            )

        self.assertTrue(tracker.requires_manual_review)
        self.assertEqual(tracker.created_resources(), [])

    def test_rejects_duplicate_trapper_item_results(self):
        client = FakeClient([[
            {"itemid": "701", "type": "2", "value_type": "3"},
            {"itemid": "702", "type": "2", "value_type": "3"},
        ]])
        repository = ItemRepository(client=client)

        with self.assertRaisesRegex(RuntimeError, "Duplicate Item key"):
            repository.ensure_trapper_item(
                "10648",
                "Vehicle: Overall Health",
                "vehicle.health.status",
            )


class HealthItemServiceTests(unittest.TestCase):

    def test_configures_all_four_health_items(self):
        repository = Mock()
        repository.ensure_trapper_item.side_effect = [
            ("1", True),
            ("2", False),
            ("3", True),
            ("4", False),
        ]

        from application.provisioning.tracker import ProvisioningTracker

        tracker = ProvisioningTracker()
        service = HealthItemService(repository=repository)
        result = service.configure("10648", tracker=tracker)

        self.assertEqual(result, {
            "created": 2,
            "existing": 2,
        })
        self.assertEqual(
            repository.ensure_trapper_item.call_count,
            len(HEALTH_ITEMS),
        )

        for invocation in repository.ensure_trapper_item.call_args_list:
            self.assertIs(invocation.kwargs["tracker"], tracker)
            self.assertEqual(
                invocation.kwargs["history"],
                "30d",
            )
            self.assertEqual(
                invocation.kwargs["trends"],
                "365d",
            )


class EquipmentServiceTests(unittest.TestCase):

    def setUp(self):
        self.host_repository = Mock()
        self.item_repository = Mock()
        self.item_repository.ensure_trapper_item.return_value = (
            "trapper-camera-1", True
        )
        self.host_repository.get_or_create_agent_interface.return_value = "20"
        self.host_repository.get_agent_interface.return_value = "10"

        self.config = {
            "monitoring": {
                "history": "30d",
                "icmp_interval": "1m",
                "service_interval": "2m",
                "icmp_packets": 10,
            },
            "camera": {
                "snapshot_interval": "5m",
                "history": "7d",
            },
        }

        self.service = EquipmentService(
            host_repository=self.host_repository,
            item_repository=self.item_repository,
            config=self.config,
        )

    def test_configures_nvr_items(self):
        result = self.service.configure_nvr(
            "10648",
            "192.168.150.205",
        )

        self.assertEqual(len(result), 3)
        self.host_repository.get_or_create_agent_interface.assert_called_once_with(
            "10648",
            "192.168.150.205",
            tracker=None,
        )

        calls = self.item_repository.ensure_item.call_args_list
        self.assertEqual(len(calls), 2)

        expected_keys = [
            "net.tcp.service[http,192.168.150.205,80]",
            "net.tcp.service[tcp,192.168.150.205,554]",
        ]
        self.assertEqual(
            [item.kwargs["key"] for item in calls],
            expected_keys,
        )

        for item in calls:
            self.assertEqual(item.kwargs["interface_id"], "20")
            self.assertEqual(item.kwargs["item_type"], 3)
            self.assertEqual(item.kwargs["history"], "30d")

        self.item_repository.ensure_icmp_item.assert_called_once()
        ping = self.item_repository.ensure_icmp_item.call_args.kwargs
        self.assertEqual(ping["interface_id"], "20")
        self.assertEqual(ping["item_type"], 3)
        self.assertEqual(ping["key"], "icmpping[192.168.150.205,10]")
        self.assertEqual(ping["legacy_key"], "icmpping[192.168.150.205]")
        self.assertEqual(ping["interval"], "1m")
        self.assertEqual(ping["history"], "30d")

    def test_configures_camera_ping_and_snapshot(self):
        result = self.service.configure_camera(
            "10648",
            1,
            "192.168.150.208",
        )

        self.assertEqual(set(result), {"ping", "snapshot"})
        self.host_repository.get_agent_interface.assert_called_once_with(
            "10648"
        )

        self.item_repository.ensure_icmp_item.assert_called_once()
        ping = self.item_repository.ensure_icmp_item.call_args.kwargs

        self.assertEqual(ping["interface_id"], "10")
        self.assertEqual(ping["item_type"], 3)
        self.assertEqual(ping["key"], "icmpping[192.168.150.208,10]")
        self.assertEqual(ping["legacy_key"], "icmpping[192.168.150.208]")
        self.assertEqual(ping["interval"], "1m")

        self.item_repository.ensure_trapper_item.assert_called_once()
        snapshot = self.item_repository.ensure_trapper_item.call_args.kwargs

        self.assertEqual(snapshot["host_id"], "10648")
        self.assertEqual(snapshot["name"], "Camera 1: Snapshot availability (Worker)")
        self.assertEqual(snapshot["key"], "camera_snapshot_available[192.168.150.208]")
        self.assertEqual(snapshot["value_type"], 3)
        self.assertEqual(snapshot["history"], "7d")
        self.assertNotIn("interface_id", snapshot)
        self.assertNotIn("interval", snapshot)

    def test_configures_one_nvr_and_three_cameras(self):
        from application.provisioning.tracker import ProvisioningTracker

        tracker = ProvisioningTracker()
        result = self.service.configure("10648", VEHICLE, tracker=tracker)

        self.assertEqual(set(result), {"nvr", "cameras"})
        self.assertEqual(len(result["nvr"]), 3)
        self.assertEqual(len(result["cameras"]), 3)
        self.assertEqual(self.item_repository.ensure_item.call_count, 2)
        self.assertEqual(self.item_repository.ensure_icmp_item.call_count, 4)
        self.assertEqual(self.item_repository.ensure_trapper_item.call_count, 3)

        for invocation in self.item_repository.ensure_item.call_args_list:
            self.assertIs(invocation.kwargs["tracker"], tracker)

        for invocation in self.item_repository.ensure_icmp_item.call_args_list:
            self.assertIs(invocation.kwargs["tracker"], tracker)

        for invocation in self.item_repository.ensure_trapper_item.call_args_list:
            self.assertIs(invocation.kwargs["tracker"], tracker)

    def test_rejects_missing_monitoring_configuration(self):
        service = EquipmentService(
            host_repository=self.host_repository,
            item_repository=self.item_repository,
            config={},
        )

        with self.assertRaises(ValueError):
            service.configure_nvr(
                "10648",
                "192.168.150.205",
            )

        self.host_repository.get_or_create_agent_interface.assert_not_called()


class VehicleProvisioningServiceTests(unittest.TestCase):

    def make_service(self):
        vehicle_service = Mock()
        vehicle_service.build_vehicle_config.return_value = dict(VEHICLE)
        vehicle_service.ensure_host.return_value = "10648"
        vehicle_service.finalize_host.return_value = {"finalized": True}

        equipment_service = Mock()
        equipment_service.configure.return_value = {"equipment": "ok"}

        trigger_service = Mock()
        trigger_service.configure.return_value = {"created": 9}

        health_service = Mock()
        health_service.configure.return_value = {"created": 4}

        service = VehicleProvisioningService(
            vehicle_service=vehicle_service,
            equipment_service=equipment_service,
            trigger_service=trigger_service,
            health_item_service=health_service,
        )

        return (
            service,
            vehicle_service,
            equipment_service,
            trigger_service,
            health_service,
        )

    def test_successful_provisioning_runs_all_stages_in_order(self):
        (
            service,
            vehicle_service,
            equipment_service,
            trigger_service,
            health_service,
        ) = self.make_service()

        result = service.provision_vehicle("1050")

        self.assertTrue(result.success)
        self.assertIsNone(result.failed_stage)
        self.assertEqual(result.host_id, "10648")
        self.assertEqual(
            list(result.stages),
            [
                "vehicle_configuration",
                "preflight",
                "host",
                "equipment",
                "triggers",
                "health_items",
                "finalize",
            ],
        )

        vehicle_service.build_vehicle_config.assert_called_once_with("1050")
        vehicle_service.ensure_host.assert_called_once()
        run_id = vehicle_service.ensure_host.call_args[0][1]
        import uuid
        self.assertEqual(str(uuid.UUID(run_id)), run_id)
        vehicle_service.finalize_host.assert_called_once_with(
            VEHICLE, "10648", run_id
        )
        tracker = equipment_service.configure.call_args.kwargs["tracker"]
        from application.provisioning.tracker import ProvisioningTracker
        self.assertIsInstance(tracker, ProvisioningTracker)
        trigger_service.configure.assert_called_once_with(
            "10648", VEHICLE, tracker=tracker
        )
        health_service.configure.assert_called_once_with(
            "10648", tracker=tracker
        )

    def test_missing_equipment_service_stops_before_host_creation(self):
        vehicle_service = Mock()
        vehicle_service.build_vehicle_config.return_value = dict(VEHICLE)

        trigger_service = Mock()
        health_service = Mock()

        service = VehicleProvisioningService(
            vehicle_service=vehicle_service,
            trigger_service=trigger_service,
            health_item_service=health_service,
        )

        result = service.provision_vehicle("1050")

        self.assertFalse(result.success)
        self.assertEqual(result.failed_stage, "preflight")
        self.assertIn("EquipmentService", result.error)
        vehicle_service.ensure_host.assert_not_called()
        vehicle_service.finalize_host.assert_not_called()
        trigger_service.configure.assert_not_called()
        health_service.configure.assert_not_called()

    def test_equipment_failure_stops_later_stages(self):
        (
            service,
            vehicle_service,
            equipment_service,
            trigger_service,
            health_service,
        ) = self.make_service()

        equipment_service.configure.side_effect = RuntimeError(
            "Equipment failure"
        )

        result = service.provision_vehicle("1050")

        self.assertFalse(result.success)
        self.assertEqual(result.failed_stage, "equipment")
        self.assertEqual(result.stages["equipment"]["status"], "failed")
        trigger_service.configure.assert_not_called()
        vehicle_service.finalize_host.assert_not_called()
        health_service.configure.assert_not_called()

    def test_trigger_failure_stops_health_stage(self):
        (
            service,
            vehicle_service,
            equipment_service,
            trigger_service,
            health_service,
        ) = self.make_service()

        trigger_service.configure.side_effect = RuntimeError(
            "Trigger failure"
        )

        result = service.provision_vehicle("1050")

        self.assertFalse(result.success)
        self.assertEqual(result.failed_stage, "triggers")
        health_service.configure.assert_not_called()
        vehicle_service.finalize_host.assert_not_called()

    def test_provision_many_continues_after_vehicle_failure(self):
        (
            service,
            vehicle_service,
            equipment_service,
            trigger_service,
            health_service,
        ) = self.make_service()

        vehicle_service.build_vehicle_config.side_effect = [
            RuntimeError("Invalid vehicle"),
            dict(VEHICLE),
        ]

        results = service.provision_many(["900", "1050"])

        self.assertEqual(len(results), 2)
        self.assertFalse(results[0].success)
        self.assertEqual(
            results[0].failed_stage,
            "vehicle_configuration",
        )
        self.assertTrue(results[1].success)
        self.assertEqual(
            vehicle_service.build_vehicle_config.call_count,
            2,
        )


class ResourceDeletionRepositoryTests(unittest.TestCase):

    def test_item_delete_success(self):
        client = FakeClient([{"itemids": ["101"]}])
        repository = ItemRepository(client=client)

        result = repository.delete_item("101")

        self.assertTrue(result["deleted"])
        self.assertEqual(client.calls[0], ("item.delete", ["101"]))
        self.assertEqual(len(client.calls), 1)

    def test_item_ambiguous_delete_verified_absent(self):
        client = FakeClient([
            {"unexpected": []},
            [],
        ])
        repository = ItemRepository(client=client)

        result = repository.delete_item("101")

        self.assertTrue(result["deleted"])
        self.assertTrue(result["verified_after_ambiguous_response"])
        self.assertEqual(
            [call[0] for call in client.calls],
            ["item.delete", "item.get"],
        )

    def test_item_delete_refuses_when_resource_still_exists(self):
        client = FakeClient([
            {},
            [{"itemid": "101"}],
        ])
        repository = ItemRepository(client=client)

        with self.assertRaises(RuntimeError):
            repository.delete_item("101")

    def test_trigger_delete_success(self):
        client = FakeClient([{"triggerids": ["201"]}])
        repository = TriggerRepository(client=client)

        result = repository.delete_trigger("201")

        self.assertTrue(result["deleted"])
        self.assertEqual(client.calls[0], ("trigger.delete", ["201"]))
        self.assertEqual(len(client.calls), 1)

    def test_trigger_ambiguous_delete_verified_absent(self):
        client = FakeClient([
            {},
            [],
        ])
        repository = TriggerRepository(client=client)

        result = repository.delete_trigger("201")

        self.assertTrue(result["deleted"])
        self.assertTrue(result["verified_after_ambiguous_response"])
        self.assertEqual(
            [call[0] for call in client.calls],
            ["trigger.delete", "trigger.get"],
        )

    def test_trigger_delete_refuses_when_resource_still_exists(self):
        client = FakeClient([
            {},
            [{"triggerid": "201"}],
        ])
        repository = TriggerRepository(client=client)

        with self.assertRaises(RuntimeError):
            repository.delete_trigger("201")

    def test_interface_delete_success(self):
        from infrastructure.zabbix.repositories.host_repository import HostRepository

        repository = HostRepository.__new__(HostRepository)
        repository.client = FakeClient([
            {"interfaceids": ["301"]},
        ])

        result = repository.delete_interface("301")

        self.assertTrue(result["deleted"])
        self.assertEqual(
            repository.client.calls[0],
            ("hostinterface.delete", ["301"]),
        )

    def test_interface_ambiguous_delete_verified_absent(self):
        from infrastructure.zabbix.repositories.host_repository import HostRepository

        repository = HostRepository.__new__(HostRepository)
        repository.client = FakeClient([
            {},
            [],
        ])

        result = repository.delete_interface("301")

        self.assertTrue(result["deleted"])
        self.assertTrue(result["verified_after_ambiguous_response"])
        self.assertEqual(
            [call[0] for call in repository.client.calls],
            ["hostinterface.delete", "hostinterface.get"],
        )

    def test_interface_delete_refuses_when_resource_still_exists(self):
        from infrastructure.zabbix.repositories.host_repository import HostRepository

        repository = HostRepository.__new__(HostRepository)
        repository.client = FakeClient([
            {},
            [{"interfaceid": "301"}],
        ])

        with self.assertRaises(RuntimeError):
            repository.delete_interface("301")


class ProvisioningTrackerRollbackTests(unittest.TestCase):

    def test_rollback_order_is_trigger_item_interface(self):
        tracker = ProvisioningTracker()
        tracker.register_created("item", "item-1")
        tracker.register_created("interface", "interface-1")
        tracker.register_created("trigger", "trigger-1")
        tracker.register_created("trigger", "trigger-2")
        tracker.register_created("item", "item-2")
        tracker.register_created("interface", "interface-2")

        self.assertEqual(
            tracker.rollback_order(),
            [
                {"type": "trigger", "id": "trigger-2"},
                {"type": "trigger", "id": "trigger-1"},
                {"type": "item", "id": "item-2"},
                {"type": "item", "id": "item-1"},
                {"type": "interface", "id": "interface-2"},
                {"type": "interface", "id": "interface-1"},
            ],
        )


class ProvisioningRollbackTests(unittest.TestCase):

    def make_service(self, verification_result=None, verification_error=None):
        vehicle_service = Mock()
        vehicle_service.build_vehicle_config.return_value = dict(VEHICLE)
        vehicle_service.ensure_host.return_value = "10648"
        vehicle_service.finalize_host.return_value = {"finalized": True}

        if verification_error:
            vehicle_service.verify_staged_host_for_rollback.side_effect = (
                verification_error
            )
        else:
            vehicle_service.verify_staged_host_for_rollback.return_value = (
                verification_result or {"verified": True}
            )

        equipment_service = Mock()
        trigger_service = Mock()
        health_service = Mock()

        service = VehicleProvisioningService(
            vehicle_service=vehicle_service,
            equipment_service=equipment_service,
            trigger_service=trigger_service,
            health_item_service=health_service,
        )

        return (
            service,
            vehicle_service,
            equipment_service,
            trigger_service,
            health_service,
        )

    def test_failure_rolls_back_only_registered_resources_in_required_order(self):
        (
            service,
            vehicle_service,
            equipment_service,
            trigger_service,
            health_service,
        ) = self.make_service()

        calls = []

        equipment_service.item_repository.delete_item.side_effect = (
            lambda resource_id: calls.append(("item", resource_id))
        )
        equipment_service.host_repository.delete_interface.side_effect = (
            lambda resource_id: calls.append(("interface", resource_id))
        )
        trigger_service.repository.delete_trigger.side_effect = (
            lambda resource_id: calls.append(("trigger", resource_id))
        )

        def fail_after_creating_resources(host_id, vehicle, tracker):
            tracker.register_created("item", "item-1")
            tracker.register_created("interface", "interface-1")
            tracker.register_created("trigger", "trigger-1")
            tracker.register_created("trigger", "trigger-2")
            tracker.register_created("item", "item-2")
            tracker.register_created("interface", "interface-2")
            raise RuntimeError("Original equipment failure")

        equipment_service.configure.side_effect = fail_after_creating_resources

        result = service.provision_vehicle("1050")

        self.assertFalse(result.success)
        self.assertEqual(result.error, "Original equipment failure")
        self.assertEqual(result.failed_stage, "equipment")
        self.assertEqual(
            calls,
            [
                ("trigger", "trigger-2"),
                ("trigger", "trigger-1"),
                ("item", "item-2"),
                ("item", "item-1"),
                ("interface", "interface-2"),
                ("interface", "interface-1"),
            ],
        )
        vehicle_service.verify_staged_host_for_rollback.assert_called_once()
        self.assertEqual(result.stages["rollback"]["status"], "completed")
        self.assertEqual(len(result.stages["rollback"]["deleted"]), 6)
        self.assertEqual(result.error, "Original equipment failure")

    def test_failed_host_verification_prevents_all_deletions(self):
        (
            service,
            vehicle_service,
            equipment_service,
            trigger_service,
            health_service,
        ) = self.make_service(
            verification_error=RuntimeError("Host ownership mismatch")
        )

        def fail_after_creation(host_id, vehicle, tracker):
            tracker.register_created("item", "item-1")
            raise RuntimeError("Original provisioning failure")

        equipment_service.configure.side_effect = fail_after_creation

        result = service.provision_vehicle("1050")

        self.assertFalse(result.success)
        self.assertEqual(result.error, "Original provisioning failure")
        equipment_service.item_repository.delete_item.assert_not_called()
        equipment_service.host_repository.delete_interface.assert_not_called()
        trigger_service.repository.delete_trigger.assert_not_called()
        self.assertEqual(
            result.stages["rollback"]["status"],
            "manual_review",
        )
        self.assertEqual(result.stages["rollback"]["deleted"], [])

    def test_delete_failure_is_recorded_and_other_resources_continue(self):
        (
            service,
            vehicle_service,
            equipment_service,
            trigger_service,
            health_service,
        ) = self.make_service()

        calls = []

        def fail_after_creation(host_id, vehicle, tracker):
            tracker.register_created("trigger", "trigger-1")
            tracker.register_created("item", "item-1")
            tracker.register_created("interface", "interface-1")
            raise RuntimeError("Original failure")

        trigger_service.repository.delete_trigger.side_effect = (
            RuntimeError("Trigger delete permission denied")
        )
        equipment_service.item_repository.delete_item.side_effect = (
            lambda resource_id: calls.append(("item", resource_id))
        )
        equipment_service.host_repository.delete_interface.side_effect = (
            lambda resource_id: calls.append(("interface", resource_id))
        )
        equipment_service.configure.side_effect = fail_after_creation

        result = service.provision_vehicle("1050")

        self.assertEqual(result.error, "Original failure")
        self.assertEqual(
            calls,
            [
                ("item", "item-1"),
                ("interface", "interface-1"),
            ],
        )
        self.assertEqual(
            result.stages["rollback"]["status"],
            "manual_review",
        )
        self.assertEqual(len(result.stages["rollback"]["errors"]), 1)
        self.assertEqual(len(result.stages["rollback"]["deleted"]), 2)



if __name__ == "__main__":
    unittest.main()
