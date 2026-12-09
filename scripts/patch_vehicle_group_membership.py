from pathlib import Path
from datetime import datetime
import shutil

repo = Path("infrastructure/zabbix/repositories/host_repository.py")
tests = Path("tests/unit/test_host_repository_vehicle_list.py")

repo_text = repo.read_text(encoding="utf-8")
test_text = tests.read_text(encoding="utf-8")

if "def get_vehicle_hosts(self):" in repo_text:
    raise SystemExit("STOP: get_vehicle_hosts already exists; no files changed.")

if "def add_vehicle_group_membership(self, vehicle_id):" in repo_text:
    raise SystemExit("STOP: membership methods already exist; no files changed.")

if "class HostRepositoryVehicleMembershipTests" in test_text:
    raise SystemExit("STOP: membership tests already exist; no files changed.")

backup_suffix = datetime.now().strftime("%Y%m%d-%H%M%S")
for path in (repo, tests):
    backup = path.with_name(path.name + ".bak-vehicle-membership-" + backup_suffix)
    shutil.copy2(str(path), str(backup))
    print("BACKUP:", backup)

vehicle_list_methods = '''
    def get_vehicle_hosts(self):
        """
        دریافت تمام Hostهای عددی عضو گروه ناوگان، مستقل از وضعیت فعال‌بودن.

        منبع حقیقت عضویت فقط Host Group تنظیم‌شده در Zabbix است.
        Hostهای تکراری بر اساس شناسه فنی یکتا و خروجی مرتب می‌شود.
        """
        settings = self.config.get("zabbix", {})
        group_name = settings.get("host_group")

        if not isinstance(group_name, str) or not group_name.strip():
            raise RuntimeError("Zabbix host_group is not configured.")

        group_id = self.get_host_group_id(group_name.strip())

        hosts = self._api("host.get", {
            "output": ["hostid", "host", "name", "status"],
            "groupids": [group_id],
            "sortfield": "host",
            "sortorder": "ASC",
        })

        if not isinstance(hosts, list):
            raise ZabbixResponseError(
                "Vehicle Host query returned an invalid response."
            )

        unique_hosts = {}

        for host in hosts:
            if not isinstance(host, dict):
                continue

            vehicle_id = str(host.get("host", ""))

            if vehicle_id.isdigit():
                unique_hosts[vehicle_id] = host

        return sorted(
            unique_hosts.values(),
            key=lambda host: int(host["host"]),
        )

    def _get_host_with_groups(self, vehicle_id):
        """دریافت Host به همراه تمام گروه‌های فعلی آن."""
        results = self._api("host.get", {
            "output": ["hostid", "host", "name", "status"],
            "selectGroups": ["groupid", "name"],
            "filter": {"host": [str(vehicle_id)]},
        })

        if not isinstance(results, list):
            raise ZabbixResponseError(
                "Host membership query returned an invalid response."
            )

        if not results:
            return None

        if len(results) != 1:
            raise RuntimeError(
                "Expected exactly one Host '%s'; found %d."
                % (vehicle_id, len(results))
            )

        host = results[0]
        groups = host.get("groups")

        if not isinstance(groups, list):
            raise ZabbixResponseError(
                "Host group membership data is missing or invalid."
            )

        for group in groups:
            if (
                not isinstance(group, dict)
                or not group.get("groupid")
            ):
                raise ZabbixResponseError(
                    "Host group membership contains an invalid entry."
                )

        return host

    @staticmethod
    def _validate_vehicle_id(vehicle_id):
        value = str(vehicle_id).strip()

        if not value.isdigit() or int(value) <= 0:
            raise ValueError("Vehicle ID must be a positive numeric value.")

        return value

    def add_vehicle_group_membership(self, vehicle_id):
        """
        افزودن Host موجود به گروه ناوگان بدون تغییر سایر گروه‌ها.

        عملیات تکراری بدون host.update و به‌صورت idempotent انجام می‌شود.
        """
        vehicle_id = self._validate_vehicle_id(vehicle_id)
        host = self._get_host_with_groups(vehicle_id)

        if host is None:
            raise RuntimeError(
                "Vehicle Host '%s' does not exist in Zabbix." % vehicle_id
            )

        settings = self.config.get("zabbix", {})
        group_name = settings.get("host_group")

        if not isinstance(group_name, str) or not group_name.strip():
            raise RuntimeError("Zabbix host_group is not configured.")

        target_group_id = str(
            self.get_host_group_id(group_name.strip())
        )

        current_groups = host["groups"]
        current_ids = [
            str(group["groupid"]) for group in current_groups
        ]

        if target_group_id in current_ids:
            return {
                "vehicle_id": vehicle_id,
                "host_id": str(host["hostid"]),
                "changed": False,
            }

        updated_ids = current_ids + [target_group_id]

        result = self._api("host.update", {
            "hostid": str(host["hostid"]),
            "groups": [
                {"groupid": group_id} for group_id in updated_ids
            ],
        })

        if (
            not isinstance(result, dict)
            or str(host["hostid"]) not in [
                str(value) for value in result.get("hostids", [])
            ]
        ):
            raise ZabbixResponseError(
                "Host group addition was not confirmed by Zabbix."
            )

        return {
            "vehicle_id": vehicle_id,
            "host_id": str(host["hostid"]),
            "changed": True,
        }

    def remove_vehicle_group_membership(self, vehicle_id):
        """
        حذف فقط عضویت Host از گروه ناوگان.

        Host، سایر گروه‌ها و تجهیزات آن حذف یا تغییر داده نمی‌شوند.
        حذف آخرین عضویت گروهی مجاز نیست.
        """
        vehicle_id = self._validate_vehicle_id(vehicle_id)
        host = self._get_host_with_groups(vehicle_id)

        if host is None:
            raise RuntimeError(
                "Vehicle Host '%s' does not exist in Zabbix." % vehicle_id
            )

        settings = self.config.get("zabbix", {})
        group_name = settings.get("host_group")

        if not isinstance(group_name, str) or not group_name.strip():
            raise RuntimeError("Zabbix host_group is not configured.")

        target_group_id = str(
            self.get_host_group_id(group_name.strip())
        )

        current_groups = host["groups"]
        current_ids = [
            str(group["groupid"]) for group in current_groups
        ]

        if target_group_id not in current_ids:
            return {
                "vehicle_id": vehicle_id,
                "host_id": str(host["hostid"]),
                "changed": False,
            }

        remaining_ids = [
            group_id for group_id in current_ids
            if group_id != target_group_id
        ]

        if not remaining_ids:
            raise RuntimeError(
                "Cannot remove the vehicle from its only Host group."
            )

        result = self._api("host.update", {
            "hostid": str(host["hostid"]),
            "groups": [
                {"groupid": group_id} for group_id in remaining_ids
            ],
        })

        if (
            not isinstance(result, dict)
            or str(host["hostid"]) not in [
                str(value) for value in result.get("hostids", [])
            ]
        ):
            raise ZabbixResponseError(
                "Host group removal was not confirmed by Zabbix."
            )

        return {
            "vehicle_id": vehicle_id,
            "host_id": str(host["hostid"]),
            "changed": True,
        }

'''

membership_tests = '''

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

    def test_remove_membership_preserves_other_groups(self):
        client = MembershipFakeClient([
            [self.make_host([
                {"groupid": "7", "name": "Other"},
                {"groupid": "20", "name": "vehicles"},
                {"groupid": "9", "name": "Another"},
            ])],
            [{"groupid": "20", "name": "vehicles"}],
            {"hostids": ["10500"]},
        ])
        repository = HostRepository(client=client)

        result = repository.remove_vehicle_group_membership("1050")

        self.assertTrue(result["changed"])
        self.assertEqual(
            client.calls[2][1]["groups"],
            [{"groupid": "7"}, {"groupid": "9"}],
        )

    def test_remove_last_group_is_rejected_without_update(self):
        client = MembershipFakeClient([
            [self.make_host([
                {"groupid": "20", "name": "vehicles"},
            ])],
            [{"groupid": "20", "name": "vehicles"}],
        ])
        repository = HostRepository(client=client)

        with self.assertRaises(RuntimeError):
            repository.remove_vehicle_group_membership("1050")

        self.assertEqual(
            [call[0] for call in client.calls],
            ["host.get", "hostgroup.get"],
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

'''

repo_marker = "    def get_active_vehicle_hosts(self):"
test_marker = '\n\nif __name__ == "__main__":'

if repo_text.count(repo_marker) != 1:
    raise SystemExit("STOP: repository insertion point is not unique.")

if test_text.count(test_marker) != 1:
    raise SystemExit("STOP: test insertion point is not unique.")

repo_text = repo_text.replace(
    repo_marker,
    vehicle_list_methods + repo_marker,
    1,
)

test_text = test_text.replace(
    test_marker,
    membership_tests + test_marker,
    1,
)

repo.write_text(repo_text, encoding="utf-8")
tests.write_text(test_text, encoding="utf-8")

print("PATCH PASS: HostRepository membership operations added.")
print("PATCH PASS: vehicle membership unit tests added.")
