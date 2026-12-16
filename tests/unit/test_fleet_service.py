import unittest

from application.fleet.overview import build_fleet_overview
from application.fleet.service import FleetService


class FakeHostRepository:
    def __init__(self, hosts):
        self.hosts = hosts

    def get_active_vehicle_hosts(self):
        return self.hosts

    def get_by_name(self, vehicle_id):
        for host in self.hosts:
            if str(host["host"]) == str(vehicle_id):
                return host
        return None


class FakeHealthService:
    def __init__(self, results):
        self.results = results
        self.calls = []

    def evaluate_vehicle(self, host_id):
        self.calls.append(str(host_id))
        return self.results[str(host_id)]


class TestBuildFleetOverview(unittest.TestCase):
    def test_counts_statuses_and_router_snmp_data(self):
        vehicles = [
            {
                "health": {"status": "healthy"},
                "equipment": {"router": {"status": "healthy", "checks": {"snmp": {"status": "healthy"}}}},
            },
            {
                "health": {"status": "healthy"},
                "equipment": {"router": {"status": "healthy", "checks": {"snmp": {"status": "unknown"}}}},
            },
            {
                "health": {"status": "problem"},
                "equipment": {"router": {"status": "healthy", "checks": {"snmp": {"status": "healthy"}}}},
            },
            {
                "health": {"status": "problem"},
                "equipment": {"router": {"status": "healthy", "checks": {"snmp": {"status": "unknown"}}}},
            },
            {"health": {"status": "unknown"}, "equipment": {}},
            {"health": {"status": "disconnected"}, "equipment": {}},
        ]

        result = build_fleet_overview(vehicles, 1234)

        self.assertEqual(result["generated_at"], 1234)
        self.assertEqual(result["counts"], {
            "total": 6,
            "healthy": 2,
            "healthy_with_data": 1,
            "healthy_without_data": 1,
            "problem": 2,
            "problem_with_data": 1,
            "problem_without_data": 1,
            "unknown": 1,
            "disconnected": 1,
            "unstable": 0,
            "unstable_severe": 0,
            "unstable_partial": 0,
            "status_distribution": {
                "healthy": 2,
                "problem": 2,
                "unknown": 1,
                "disconnected": 1,
                "unstable": 0,
            },
        })

    def test_counts_severe_and_partial_ping_instability_without_double_counting(self):
        vehicles = [
            {
                "health": {"status": "healthy"},
                "equipment": {"router": {
                    "checks": {"ping": {"status": "unstable"}},
                    "severe_network_instability": {"severe": True},
                }},
            },
            {
                "health": {"status": "healthy"},
                "equipment": {"router": {
                    "checks": {"ping": {"status": "healthy"}},
                    "severe_network_instability": {"severe": True},
                }},
            },
            {
                "health": {"status": "unstable"},
                "equipment": {"router": {
                    "checks": {"ping": {"status": "unstable"}},
                    "severe_network_instability": {"severe": False},
                }},
            },
            {
                "health": {"status": "healthy"},
                "equipment": {"router": {
                    "checks": {"ping": {"status": "healthy"}},
                }},
            },
        ]

        counts = build_fleet_overview(vehicles, 10)["counts"]
        self.assertEqual(counts["unstable_severe"], 2)
        self.assertEqual(counts["unstable_partial"], 1)
        self.assertEqual(counts["unstable"], 3)
        self.assertEqual(counts["healthy"], 3)
        self.assertEqual(counts["status_distribution"]["unstable"], 1)

    def test_snmp_data_is_independent_from_router_health(self):
        vehicles = [{
            "health": {"status": "healthy"},
            "equipment": {"router": {
                "status": "healthy", "checks": {"snmp": {"status": "unknown"}}
            }},
        }]
        result = build_fleet_overview(vehicles, 10)
        self.assertEqual(result["counts"]["healthy"], 1)
        self.assertEqual(result["counts"]["healthy_with_data"], 0)
        self.assertEqual(result["counts"]["healthy_without_data"], 1)

    def test_does_not_mutate_vehicle_list(self):
        vehicles = [{"health": {"status": "healthy"}, "equipment": {}}]
        original = [dict(vehicles[0])]

        build_fleet_overview(vehicles, 10)

        self.assertEqual(vehicles, original)


class TestFleetService(unittest.TestCase):
    def test_builds_vehicle_records_from_hosts_and_health(self):
        hosts = [
            {
                "hostid": "1001",
                "host": "1050",
                "name": "Vehicle 1050",
                "status": "0",
            },
            {
                "hostid": "1002",
                "host": "1051",
                "name": "Vehicle 1051",
                "status": "1",
            },
        ]
        health_results = {
            "1001": {
                "status": "healthy",
                "problems": [],
                "unknowns": ["wifi"],
                "disconnected_count": 0,
                "equipment": {"router": {"status": "healthy"}},
            },
            "1002": {
                "status": "disconnected",
                "problems": ["router"],
                "unknowns": [],
                "disconnected_count": 1,
                "equipment": {"router": {"status": "disconnected"}},
            },
        }
        health_service = FakeHealthService(health_results)
        service = FleetService(
            FakeHostRepository(hosts),
            health_service,
            clock=lambda: 1700000000,
        )

        result = service.get_fleet()

        self.assertEqual(health_service.calls, ["1001", "1002"])
        self.assertEqual(result["generated_at"], 1700000000)
        self.assertEqual(result["counts"]["total"], 2)
        self.assertEqual(result["counts"]["healthy"], 1)
        self.assertEqual(result["counts"]["disconnected"], 1)
        self.assertEqual(result["vehicles"][0]["vehicle_id"], "1050")
        self.assertTrue(result["vehicles"][0]["host_enabled"])
        self.assertEqual(result["vehicles"][0]["unknowns_count"], 1)
        self.assertFalse(result["vehicles"][1]["host_enabled"])
        self.assertEqual(result["vehicles"][1]["disconnected_count"], 1)

    def test_get_vehicle_returns_vehicle_details(self):
        host = {
            "hostid": "1001",
            "host": "1050",
            "name": "Vehicle 1050",
            "status": "0",
        }
        health = {
            "status": "healthy",
            "problems": [],
            "unknowns": [],
            "disconnected_count": 0,
            "equipment": {"router": {"status": "healthy"}},
        }
        health_service = FakeHealthService({"1001": health})
        service = FleetService(
            FakeHostRepository([host]),
            health_service,
            clock=lambda: 10,
        )

        result = service.get_vehicle("1050")

        self.assertEqual(result["vehicle_id"], "1050")
        self.assertEqual(result["host_id"], "1001")
        self.assertTrue(result["host_enabled"])
        self.assertEqual(result["health"]["status"], "healthy")
        self.assertNotIn("equipment", result["health"])
        self.assertEqual(
            result["equipment"]["router"]["status"], "healthy"
        )
        self.assertEqual(
            result["schema_version"], 1
        )

    def test_get_vehicle_returns_none_when_host_is_missing(self):
        service = FleetService(
            FakeHostRepository([]),
            FakeHealthService({}),
        )

        self.assertIsNone(service.get_vehicle("1050"))

    def test_get_vehicle_rejects_non_numeric_id(self):
        service = FleetService(
            FakeHostRepository([]),
            FakeHealthService({}),
        )

        with self.assertRaises(ValueError):
            service.get_vehicle("vehicle-1050")

    def test_empty_fleet(self):
        service = FleetService(
            FakeHostRepository([]),
            FakeHealthService({}),
            clock=lambda: 42,
        )

        result = service.get_fleet()

        self.assertEqual(result["generated_at"], 42)
        self.assertEqual(result["counts"]["total"], 0)
        self.assertEqual(result["vehicles"], [])


if __name__ == "__main__":
    unittest.main()
