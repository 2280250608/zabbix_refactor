"""
تست‌های Repository مربوط به Triggerهای هشدار Reboot و Overnight.
هدف: بررسی پارامترهای API، استخراج تگ‌ها و نگاشت Hostها بدون اتصال واقعی به Zabbix.
وابستگی‌ها: unittest و FakeClient.
محدودیت: تمام پاسخ‌های Zabbix در این تست‌ها شبیه‌سازی می‌شوند.
"""

import unittest

from infrastructure.zabbix.exceptions import ZabbixResponseError
from infrastructure.zabbix.repositories.trigger_repository import TriggerRepository


class FakeClient:
    def __init__(self, response):
        self.response = response
        self.calls = []

    def api_call(self, method, params):
        self.calls.append((method, params))
        if isinstance(self.response, Exception):
            raise self.response
        return self.response


class FleetAlertTriggerRepositoryTests(unittest.TestCase):

    def test_empty_host_list_does_not_call_api(self):
        client = FakeClient([])
        repository = TriggerRepository(client=client)

        self.assertEqual(repository.get_fleet_alert_triggers([]), {})
        self.assertEqual(client.calls, [])

    def test_queries_exact_legacy_descriptions_and_tags(self):
        client = FakeClient([])
        repository = TriggerRepository(client=client)

        repository.get_fleet_alert_triggers(["100", "101", "100"])

        method, params = client.calls[0]

        self.assertEqual(method, "trigger.get")
        self.assertEqual(params["hostids"], ["100", "101"])
        self.assertEqual(
            params["filter"]["description"],
            [
                "Fleet: Router rebooted during current day",
                "Fleet: Router boot belongs to previous day",
            ],
        )
        self.assertEqual(
            params["selectHosts"],
            ["hostid", "host", "name"],
        )
        self.assertEqual(params["selectTags"], "extend")

    def test_maps_reboot_trigger_by_host_and_type(self):
        client = FakeClient([
            {
                "triggerid": "501",
                "tags": [
                    {"tag": "fleet_alert_type", "value": "reboot"}
                ],
                "hosts": [
                    {
                        "hostid": "1050",
                        "host": "1050",
                        "name": "Vehicle 1050",
                    }
                ],
            }
        ])
        repository = TriggerRepository(client=client)

        result = repository.get_fleet_alert_triggers(["1050"])

        self.assertEqual(
            result[("1050", "reboot")],
            {
                "triggerid": "501",
                "host": "1050",
                "host_name": "Vehicle 1050",
            },
        )

    def test_maps_overnight_trigger(self):
        client = FakeClient([
            {
                "triggerid": "502",
                "tags": [
                    {"tag": "fleet_alert_type", "value": "overnight"}
                ],
                "hosts": [
                    {
                        "hostid": "1050",
                        "host": "1050",
                        "name": "Vehicle 1050",
                    }
                ],
            }
        ])
        repository = TriggerRepository(client=client)

        result = repository.get_fleet_alert_triggers(["1050"])

        self.assertIn(("1050", "overnight"), result)
        self.assertEqual(
            result[("1050", "overnight")]["triggerid"],
            "502",
        )

    def test_ignores_unknown_or_missing_alert_tags(self):
        client = FakeClient([
            {
                "triggerid": "501",
                "tags": [
                    {"tag": "fleet_alert_type", "value": "unknown"}
                ],
                "hosts": [{"hostid": "1050", "host": "1050", "name": "Vehicle 1050"}],
            },
            {
                "triggerid": "502",
                "tags": [],
                "hosts": [{"hostid": "1050", "host": "1050", "name": "Vehicle 1050"}],
            },
        ])
        repository = TriggerRepository(client=client)

        self.assertEqual(repository.get_fleet_alert_triggers(["1050"]), {})

    def test_maps_one_trigger_to_multiple_hosts(self):
        client = FakeClient([
            {
                "triggerid": "501",
                "tags": [
                    {"tag": "fleet_alert_type", "value": "reboot"}
                ],
                "hosts": [
                    {"hostid": "1050", "host": "1050", "name": "Vehicle 1050"},
                    {"hostid": "1051", "host": "1051", "name": "Vehicle 1051"},
                ],
            }
        ])
        repository = TriggerRepository(client=client)

        result = repository.get_fleet_alert_triggers(["1050", "1051"])

        self.assertEqual(result[("1050", "reboot")]["triggerid"], "501")
        self.assertEqual(result[("1051", "reboot")]["triggerid"], "501")

    def test_rejects_invalid_api_response(self):
        repository = TriggerRepository(client=FakeClient({"error": "invalid"}))

        with self.assertRaises(ZabbixResponseError):
            repository.get_fleet_alert_triggers(["1050"])


if __name__ == "__main__":
    unittest.main()
