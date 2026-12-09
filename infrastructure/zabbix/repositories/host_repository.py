"""
مسئولیت: دسترسی و مدیریت Host و Interface در Zabbix.
وظایف:
- جست‌وجوی Host بر اساس نام فنی
- ساخت Host خودرو با رابط SNMPv3 و Template روتر
- یافتن گروه و Template موردنیاز
- یافتن یا ایجاد رابط Agent برای NVR
وابستگی‌ها: ZabbixClient و تنظیمات مرکزی.
محدودیت:
- Host موجود را بدون تغییر برمی‌گرداند.
- اطلاعات SNMP و Secretها را Log نمی‌کند.
- این Repository مسئول ساخت Item و Trigger نیست.
"""

from infrastructure.zabbix.client import ZabbixClient
from infrastructure.zabbix.exceptions import (
    ZabbixConnectionError,
    ZabbixResponseError,
)


class HostRepository:
    def __init__(self, client=None, config=None):
        self.client = client or ZabbixClient(config=config)
        self.config = config if config is not None else self.client.config

    def _api(self, method, params):
        return self.client.api_call(method, params)

    @staticmethod
    def _single_result(results, description):
        if not results:
            raise RuntimeError("%s not found." % description)

        if len(results) != 1:
            raise RuntimeError(
                "Expected exactly one %s; found %d."
                % (description, len(results))
            )

        return results[0]

    def get_by_name(self, host_name):
        """رکورد Host را با نام فنی دریافت می‌کند؛ نتیجه مبهم پذیرفته نیست."""
        results = self._api("host.get", {
            "output": ["hostid", "host", "name", "status"],
            "filter": {"host": [str(host_name)]},
        })

        if not isinstance(results, list):
            raise ZabbixResponseError(
                "Host query returned an invalid response."
            )

        if not results:
            return None

        if len(results) != 1:
            raise RuntimeError(
                "Expected exactly one Host '%s'; found %d."
                % (host_name, len(results))
            )

        return results[0]

    def get_host_id(self, host_name):
        """دریافت شناسه Host؛ نتیجه خالی یا مبهم پذیرفته نمی‌شود."""
        results = self._api("host.get", {
            "output": ["hostid", "host", "name"],
            "filter": {"host": [str(host_name)]},
        })

        if not isinstance(results, list):
            raise ZabbixResponseError(
                "Host query returned an invalid response."
            )

        if not results:
            return None

        if len(results) != 1:
            raise RuntimeError(
                "Expected exactly one Host '%s'; found %d."
                % (host_name, len(results))
            )

        host_id = results[0].get("hostid")
        if not host_id:
            raise ZabbixResponseError(
                "Host query result does not contain hostid."
            )

        return str(host_id)

    def get_host_group_id(self, group_name):
        results = self._api("hostgroup.get", {
            "output": ["groupid", "name"],
            "filter": {"name": [group_name]},
        })

        group = self._single_result(results, "Host group")
        return group["groupid"]

    def _ensure_removed_host_group(self):
        """یافتن یا ایجاد گروه رزروشده خودروهای خارج‌شده از ناوگان."""
        group_name = "Fleet Removed"

        results = self._api("hostgroup.get", {
            "output": ["groupid", "name"],
            "filter": {"name": [group_name]},
        })

        if not isinstance(results, list):
            raise ZabbixResponseError(
                "Fleet Removed group query returned an invalid response."
            )

        if len(results) > 1:
            raise RuntimeError(
                "Multiple Fleet Removed groups were found."
            )

        if len(results) == 1:
            group_id = results[0].get("groupid")
            if not group_id:
                raise ZabbixResponseError(
                    "Fleet Removed group does not contain groupid."
                )
            return str(group_id)

        try:
            self._api("hostgroup.create", {"name": group_name})
        except Exception:
            # نتیجه مبهم ایجاد فقط با استعلام مجدد تعیین تکلیف می‌شود.
            pass

        verified = self._api("hostgroup.get", {
            "output": ["groupid", "name"],
            "filter": {"name": [group_name]},
        })

        if not isinstance(verified, list) or len(verified) != 1:
            raise RuntimeError(
                "Fleet Removed group creation could not be verified."
            )

        group_id = verified[0].get("groupid")
        if not group_id:
            raise ZabbixResponseError(
                "Verified Fleet Removed group has no groupid."
            )

        return str(group_id)

    def get_hosts_by_group(self, group_name=None):
        """
        دریافت تمام Hostهای یک گروه، بدون فیلتر وضعیت یا نام فنی.

        این متد برای گزارش‌هایی است که باید رفتار تاریخی گزارش قدیمی
        را حفظ کنند و به فهرست خودروهای فعال محدود نیستند.
        """
        if group_name is None:
            settings = self.config.get("zabbix", {})
            group_name = settings.get("host_group")

        if not isinstance(group_name, str) or not group_name.strip():
            raise RuntimeError("Zabbix host_group is not configured.")

        group_id = self.get_host_group_id(group_name.strip())

        hosts = self._api("host.get", {
            "output": ["hostid", "host", "name"],
            "groupids": [group_id],
            "sortfield": "host",
        })

        if not isinstance(hosts, list):
            raise ZabbixResponseError(
                "Host group query returned an invalid response."
            )

        return hosts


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
            "selectTags": "extend",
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

        tags = host.get("tags")
        if not isinstance(tags, list):
            raise ZabbixResponseError(
                "Host tag data is missing or invalid."
            )

        for tag in tags:
            if (
                not isinstance(tag, dict)
                or not isinstance(tag.get("tag"), str)
                or not isinstance(tag.get("value", ""), str)
            ):
                raise ZabbixResponseError(
                    "Host tag data contains an invalid entry."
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
        افزودن Host موجود به گروه ناوگان.

        در صورت عضویت قبلی در Fleet Removed، عضویت رزروشده حذف می‌شود.
        سایر گروه‌های Host بدون تغییر باقی می‌مانند.
        """
        vehicle_id = self._validate_vehicle_id(vehicle_id)
        host = self._get_host_with_groups(vehicle_id)

        if host is None:
            raise RuntimeError(
                "Vehicle Host '%s' does not exist in Zabbix." % vehicle_id
            )

        if any(
            group.get("name") == "Fleet Provisioning"
            for group in host["groups"]
        ):
            raise RuntimeError(
                "Host is in Fleet Provisioning; manual recovery required."
            )

        if any(
            tag.get("tag") == "fleet_provisioning_run"
            for tag in host["tags"]
        ):
            raise RuntimeError(
                "Host has a provisioning marker; manual recovery required."
            )

        settings = self.config.get("zabbix", {})
        group_name = settings.get("host_group")

        if not isinstance(group_name, str) or not group_name.strip():
            raise RuntimeError("Zabbix host_group is not configured.")

        target_group_id = str(
            self.get_host_group_id(group_name.strip())
        )

        removed_groups = [
            group for group in host["groups"]
            if group.get("name") == "Fleet Removed"
        ]
        if len(removed_groups) > 1:
            raise RuntimeError(
                "Host belongs to multiple Fleet Removed groups."
            )

        removed_ids = {
            str(group["groupid"]) for group in removed_groups
        }
        if target_group_id in removed_ids:
            raise RuntimeError(
                "Fleet Removed group conflicts with the configured fleet group."
            )

        current_ids = [
            str(group["groupid"]) for group in host["groups"]
        ]
        updated_ids = [
            group_id for group_id in current_ids
            if group_id not in removed_ids
        ]

        if target_group_id not in updated_ids:
            updated_ids.append(target_group_id)

        if updated_ids == current_ids:
            return {
                "vehicle_id": vehicle_id,
                "host_id": str(host["hostid"]),
                "changed": False,
            }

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
        انتقال Host از گروه ناوگان به Fleet Removed.

        خود Host، تاریخچه، تجهیزات و عضویت در سایر گروه‌ها حفظ می‌شوند.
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

        current_ids = [
            str(group["groupid"]) for group in host["groups"]
        ]

        if target_group_id not in current_ids:
            return {
                "vehicle_id": vehicle_id,
                "host_id": str(host["hostid"]),
                "changed": False,
            }

        removed_groups = [
            group for group in host["groups"]
            if group.get("name") == "Fleet Removed"
        ]
        if len(removed_groups) > 1:
            raise RuntimeError(
                "Host belongs to multiple Fleet Removed groups."
            )

        removed_group_id = (
            str(removed_groups[0]["groupid"])
            if removed_groups
            else self._ensure_removed_host_group()
        )

        if removed_group_id == target_group_id:
            raise RuntimeError(
                "Fleet Removed group conflicts with the configured fleet group."
            )

        updated_ids = [
            group_id for group_id in current_ids
            if group_id != target_group_id
        ]

        if removed_group_id not in updated_ids:
            updated_ids.append(removed_group_id)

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
                "Host transfer to Fleet Removed was not confirmed by Zabbix."
            )

        return {
            "vehicle_id": vehicle_id,
            "host_id": str(host["hostid"]),
            "changed": True,
        }

    def get_active_vehicle_hosts(self):
        """
        دریافت اطلاعات کامل خودروهای فعال از Host Group تنظیم‌شده.

        فقط Hostهای فعال با نام فنی عددی پذیرفته می‌شوند.
        خروجی بر اساس شناسه عددی خودرو مرتب و موارد تکراری حذف می‌شوند.
        """
        settings = self.config.get("zabbix", {})
        group_name = settings.get("host_group")

        if not isinstance(group_name, str) or not group_name.strip():
            raise RuntimeError(
                "Zabbix host_group is not configured."
            )

        group_id = self.get_host_group_id(group_name)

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
            vehicle_id = str(host.get("host", ""))

            if (
                vehicle_id.isdigit()
                and str(host.get("status")) == "0"
            ):
                unique_hosts[vehicle_id] = host

        return sorted(
            unique_hosts.values(),
            key=lambda host: int(host["host"]),
        )

    def get_active_vehicle_ids(self):
        """دریافت شناسه فنی خودروهای فعال."""
        return [
            host["host"]
            for host in self.get_active_vehicle_hosts()
        ]

    def get_template_id(self, template_name):
        results = self._api("template.get", {
            "output": ["templateid", "host", "name"],
            "filter": {"host": [template_name]},
        })

        template = self._single_result(results, "Zabbix template")
        return template["templateid"]

    def validate_vehicle_host_configuration(self):
        """
        تنظیمات ساخت Host را بررسی می‌کند.
        فقط APIهای خواندنی hostgroup.get و template.get اجرا می‌شوند.
        هیچ Secretای در خطاها یا خروجی ثبت نمی‌شود.
        """
        settings = self.config.get("zabbix")
        snmp = self.config.get("snmp")

        if not isinstance(settings, dict):
            raise RuntimeError("Missing Zabbix provisioning configuration.")
        if not isinstance(snmp, dict):
            raise RuntimeError("Missing SNMP provisioning configuration.")

        for key in ("host_group", "router_template"):
            value = settings.get(key)
            if not isinstance(value, str) or not value.strip():
                raise RuntimeError(
                    "Missing or invalid zabbix.%s." % key
                )

        required = (
            "port", "version", "security_name", "security_level",
            "auth_protocol", "priv_protocol",
            "auth_passphrase", "priv_passphrase",
        )
        missing = [key for key in required if key not in snmp]
        if missing:
            raise RuntimeError(
                "SNMP configuration is missing: %s"
                % ", ".join(missing)
            )

        try:
            port = int(snmp["port"])
            version = int(snmp["version"])
            security_level = int(snmp["security_level"])
            auth_protocol = int(snmp["auth_protocol"])
            priv_protocol = int(snmp["priv_protocol"])
        except (TypeError, ValueError):
            raise RuntimeError("Invalid numeric SNMP configuration.")

        if not 1 <= port <= 65535:
            raise RuntimeError("SNMP port must be between 1 and 65535.")
        if version != 3:
            raise RuntimeError("Only SNMP version 3 is supported.")
        if security_level not in (1, 2, 3):
            raise RuntimeError("Invalid SNMP security level.")
        if not 0 <= auth_protocol <= 5:
            raise RuntimeError("Invalid SNMP authentication protocol.")
        if not 0 <= priv_protocol <= 5:
            raise RuntimeError("Invalid SNMP privacy protocol.")

        security_name = snmp.get("security_name")
        if not isinstance(security_name, str) or not security_name.strip():
            raise RuntimeError("SNMP security_name is required.")

        auth_passphrase = snmp.get("auth_passphrase")
        priv_passphrase = snmp.get("priv_passphrase")

        if not isinstance(auth_passphrase, str):
            raise RuntimeError("Invalid SNMP authentication passphrase.")
        if not isinstance(priv_passphrase, str):
            raise RuntimeError("Invalid SNMP privacy passphrase.")

        if security_level >= 2 and not auth_passphrase:
            raise RuntimeError(
                "SNMP authentication passphrase is required."
            )
        if security_level >= 3 and not priv_passphrase:
            raise RuntimeError(
                "SNMP privacy passphrase is required."
            )

        # بررسی وجود واقعی منابع در Zabbix؛ فقط عملیات خواندنی
        self.get_host_group_id(settings["host_group"].strip())
        self.get_template_id(settings["router_template"].strip())

        return True


    def check_vehicle_ip_conflicts(self, ip_addresses):
        """
        بررسی IPهای خودرو در برابر تمام Interfaceهای تمام Hostها.
        این متد فقط خواندنی است و هیچ تغییری در Zabbix ایجاد نمی‌کند.
        """
        import ipaddress

        if not isinstance(ip_addresses, (list, tuple, set)):
            raise ValueError("Vehicle IP addresses must be a collection.")

        normalized = []
        for value in ip_addresses:
            if not isinstance(value, str) or not value.strip():
                raise ValueError("Invalid vehicle IP address.")
            try:
                address = str(ipaddress.ip_address(value.strip()))
            except ValueError:
                raise ValueError("Invalid vehicle IP address: %s" % value)
            normalized.append(address)

        if not normalized:
            raise ValueError("No vehicle IP addresses were provided.")

        if len(normalized) != len(set(normalized)):
            raise RuntimeError(
                "Vehicle network configuration contains duplicate IP addresses."
            )

        hosts = self._api("host.get", {
            "output": ["hostid", "host", "name"],
            "selectInterfaces": [
                "interfaceid", "ip", "dns", "useip", "type", "main"
            ],
        })

        if not isinstance(hosts, list):
            raise ZabbixResponseError(
                "Host interface scan returned an invalid response."
            )

        requested = set(normalized)
        conflicts = {}

        for host in hosts:
            if not isinstance(host, dict):
                raise ZabbixResponseError(
                    "Host interface scan contains an invalid Host."
                )

            interfaces = host.get("interfaces")
            if not isinstance(interfaces, list):
                raise ZabbixResponseError(
                    "Host interface scan is missing interface data."
                )

            for interface in interfaces:
                if not isinstance(interface, dict):
                    raise ZabbixResponseError(
                        "Host interface scan contains an invalid interface."
                    )

                if str(interface.get("useip", "1")) != "1":
                    continue

                raw_ip = interface.get("ip")
                if not raw_ip:
                    continue

                try:
                    address = str(ipaddress.ip_address(raw_ip))
                except ValueError:
                    continue

                if address in requested:
                    conflicts.setdefault(address, []).append({
                        "hostid": str(host.get("hostid", "")),
                        "host": host.get("host"),
                        "name": host.get("name"),
                        "interfaceid": str(
                            interface.get("interfaceid", "")
                        ),
                    })

        if conflicts:
            details = []
            for address in sorted(conflicts):
                owners = conflicts[address]
                descriptions = [
                    "%s (hostid=%s, interfaceid=%s)" % (
                        owner.get("host") or owner.get("name") or "unknown",
                        owner.get("hostid"),
                        owner.get("interfaceid"),
                    )
                    for owner in owners
                ]
                details.append("%s: %s" % (
                    address, ", ".join(descriptions)
                ))

            raise RuntimeError(
                "Vehicle IP conflict detected: " + "; ".join(details)
            )

        return {
            "checked": sorted(requested),
            "conflicts": [],
        }

    def ensure_staging_group(self):
        """یافتن یا ایجاد گروه مشترک Provisioning."""
        group_name = "Fleet Provisioning"

        results = self._api("hostgroup.get", {
            "output": ["groupid", "name"],
            "filter": {"name": [group_name]},
        })

        if not isinstance(results, list):
            raise ZabbixResponseError(
                "Staging Host group query returned an invalid response."
            )

        if len(results) > 1:
            raise RuntimeError(
                "Multiple Fleet Provisioning groups were found."
            )

        if len(results) == 1:
            group_id = results[0].get("groupid")
            if not group_id:
                raise ZabbixResponseError(
                    "Staging group result does not contain groupid."
                )
            return str(group_id)

        try:
            result = self._api("hostgroup.create", {
                "name": group_name,
            })
            ids = result.get("groupids", []) if isinstance(result, dict) else []
            if len(ids) == 1 and ids[0]:
                return str(ids[0])
        except Exception:
            # پاسخ مبهم: فقط با جست‌وجوی مجدد می‌توان وجود گروه را اثبات کرد.
            pass

        verified = self._api("hostgroup.get", {
            "output": ["groupid", "name"],
            "filter": {"name": [group_name]},
        })

        if not isinstance(verified, list) or len(verified) != 1:
            raise RuntimeError(
                "Staging group creation could not be verified; manual review required."
            )

        group_id = verified[0].get("groupid")
        if not group_id:
            raise ZabbixResponseError(
                "Verified staging group does not contain groupid."
            )

        return str(group_id)

    def _find_host_by_run_marker(self, vehicle_id, run_id):
        """یافتن Host فقط در صورت تطبیق دقیق نام و UUID مالکیت."""
        results = self._api("host.get", {
            "output": ["hostid", "host", "name", "status"],
            "selectTags": "extend",
            "selectGroups": ["groupid", "name"],
            "filter": {"host": [str(vehicle_id)]},
        })

        if not isinstance(results, list):
            raise ZabbixResponseError(
                "Provisioning Host verification returned an invalid response."
            )

        if len(results) > 1:
            raise RuntimeError(
                "Multiple Hosts found for vehicle %s." % vehicle_id
            )

        if not results:
            return None

        host = results[0]
        matching = [
            tag for tag in (host.get("tags") or [])
            if isinstance(tag, dict)
            and tag.get("tag") == "fleet_provisioning_run"
            and tag.get("value") == str(run_id)
        ]

        if len(matching) != 1:
            return None

        return host

    def create_staged_vehicle_host(
        self, vehicle_id, router_ip, run_id
    ):
        """
        ساخت Host غیرفعال در Staging با نشانگر UUID.
        Host موجود هرگز به‌عنوان Host ساخته‌شده توسط این اجرا پذیرفته نمی‌شود.
        """
        import uuid

        vehicle_id = self._validate_vehicle_id(vehicle_id)

        try:
            parsed_run_id = uuid.UUID(str(run_id))
        except (ValueError, TypeError, AttributeError):
            raise ValueError("Provisioning run_id must be a valid UUID.")

        run_id = str(parsed_run_id)

        existing = self.get_by_name(vehicle_id)
        if existing is not None:
            raise RuntimeError(
                "Host already exists; automatic provisioning is refused."
            )

        settings = self.config.get("zabbix", {})
        snmp = self.config.get("snmp", {})

        if not isinstance(settings, dict) or not isinstance(snmp, dict):
            raise RuntimeError("Provisioning configuration is missing.")

        template_name = settings.get("router_template")
        if not isinstance(template_name, str) or not template_name.strip():
            raise RuntimeError("Router template is not configured.")

        staging_group_id = self.ensure_staging_group()
        template_id = self.get_template_id(template_name.strip())

        interface = {
            "type": 2,
            "main": 1,
            "useip": 1,
            "ip": router_ip,
            "dns": "",
            "port": str(snmp["port"]),
            "details": {
                "version": int(snmp["version"]),
                "bulk": 1,
                "securityname": snmp["security_name"],
                "securitylevel": int(snmp["security_level"]),
                "authprotocol": int(snmp["auth_protocol"]),
                "privprotocol": int(snmp["priv_protocol"]),
                "authpassphrase": snmp["auth_passphrase"],
                "privpassphrase": snmp["priv_passphrase"],
            },
        }

        params = {
            "host": vehicle_id,
            "name": "Vehicle " + vehicle_id,
            "status": 1,
            "groups": [{"groupid": staging_group_id}],
            "templates": [{"templateid": str(template_id)}],
            "interfaces": [interface],
            "tags": [{
                "tag": "fleet_provisioning_run",
                "value": run_id,
            }],
        }

        created_host_id = None
        try:
            result = self._api("host.create", params)
            ids = result.get("hostids", []) if isinstance(result, dict) else []
            if len(ids) == 1 and ids[0]:
                created_host_id = str(ids[0])
        except Exception:
            # پاسخ مبهم: مالکیت فقط با UUID قابل اثبات است.
            pass

        # پاسخ موفق نیز باید با UUID از Zabbix بازخوانی و تأیید شود.
        verified = self._find_host_by_run_marker(vehicle_id, run_id)
        if verified is None:
            raise RuntimeError(
                "Host creation is ambiguous and ownership could not be proven; "
                "manual review required. No Host was deleted."
            )

        if (
            created_host_id is not None
            and str(verified.get("hostid")) != created_host_id
        ):
            raise RuntimeError(
                "Created Host ID does not match the UUID-owned Host."
            )

        if str(verified.get("status")) != "1":
            raise RuntimeError(
                "Verified staged Host is not disabled; manual review required."
            )

        group_ids = {
            str(group.get("groupid"))
            for group in (verified.get("groups") or [])
            if isinstance(group, dict) and group.get("groupid")
        }
        if group_ids != {staging_group_id}:
            raise RuntimeError(
                "Verified Host is not exclusively in the staging group."
            )

        return str(verified["hostid"])

    def finalize_staged_vehicle_host(
        self, vehicle_id, host_id, run_id
    ):
        """
        فعال‌سازی و انتقال Host با یک host.update.
        مالکیت UUID و وضعیت فعلی پیش از تغییر بررسی می‌شوند.
        """
        import uuid

        vehicle_id = self._validate_vehicle_id(vehicle_id)
        try:
            run_id = str(uuid.UUID(str(run_id)))
        except (ValueError, TypeError, AttributeError):
            raise ValueError("Provisioning run_id must be a valid UUID.")

        host = self._find_host_by_run_marker(vehicle_id, run_id)
        if host is None:
            raise RuntimeError(
                "Host ownership marker is missing; finalization refused."
            )

        if str(host.get("hostid")) != str(host_id):
            raise RuntimeError(
                "Host ID does not match the provisioning run."
            )

        if str(host.get("status")) != "1":
            raise RuntimeError(
                "Host is not disabled; finalization precondition failed."
            )

        staging_group_id = self.get_host_group_id("Fleet Provisioning")
        current_group_ids = {
            str(group.get("groupid"))
            for group in (host.get("groups") or [])
            if isinstance(group, dict) and group.get("groupid")
        }

        if current_group_ids != {str(staging_group_id)}:
            raise RuntimeError(
                "Host group state changed; finalization refused."
            )

        settings = self.config.get("zabbix", {})
        vehicle_group_name = settings.get("host_group")
        if not isinstance(vehicle_group_name, str) or not vehicle_group_name.strip():
            raise RuntimeError("Vehicle Host group is not configured.")

        vehicle_group_id = str(
            self.get_host_group_id(vehicle_group_name.strip())
        )

        remaining_tags = []
        marker_count = 0

        for tag in (host.get("tags") or []):
            if not isinstance(tag, dict):
                raise ZabbixResponseError(
                    "Host tag data is invalid; finalization refused."
                )

            if (
                tag.get("tag") == "fleet_provisioning_run"
                and tag.get("value") == run_id
            ):
                marker_count += 1
                continue

            remaining_tags.append({
                "tag": tag.get("tag", ""),
                "value": tag.get("value", ""),
            })

        if marker_count != 1:
            raise RuntimeError(
                "Expected exactly one ownership marker; finalization refused."
            )

        params = {
            "hostid": str(host_id),
            "groups": [{"groupid": vehicle_group_id}],
            "status": 0,
            "tags": remaining_tags,
        }

        try:
            result = self._api("host.update", params)
            ids = result.get("hostids", []) if isinstance(result, dict) else []
            if len(ids) == 1 and str(ids[0]) == str(host_id):
                return {
                    "host_id": str(host_id),
                    "finalized": True,
                }
        except Exception:
            pass

        # پاسخ مبهم: وضعیت نهایی را فقط با خواندن مجدد بررسی می‌کنیم.
        check = self._api("host.get", {
            "output": ["hostid", "host", "status"],
            "selectGroups": ["groupid", "name"],
            "selectTags": "extend",
            "hostids": [str(host_id)],
        })

        if not isinstance(check, list) or len(check) != 1:
            raise RuntimeError(
                "Finalization result is ambiguous; manual review required."
            )

        final_host = check[0]
        final_groups = {
            str(group.get("groupid"))
            for group in (final_host.get("groups") or [])
            if isinstance(group, dict) and group.get("groupid")
        }
        marker_remains = any(
            isinstance(tag, dict)
            and tag.get("tag") == "fleet_provisioning_run"
            for tag in (final_host.get("tags") or [])
        )

        if (
            str(final_host.get("hostid")) == str(host_id)
            and str(final_host.get("host")) == vehicle_id
            and str(final_host.get("status")) == "0"
            and final_groups == {vehicle_group_id}
            and not marker_remains
        ):
            return {
                "host_id": str(host_id),
                "finalized": True,
                "verified_after_ambiguous_response": True,
            }

        raise RuntimeError(
            "Finalization could not be verified; manual review required."
        )

    def create_vehicle_host(self, vehicle_id, router_ip):
        host_name = str(vehicle_id)
        visible_name = "Vehicle " + host_name

        existing_id = self.get_host_id(host_name)
        if existing_id:
            return existing_id

        try:
            snmp = self.config["snmp"]
            settings = self.config["zabbix"]
            group_name = settings["host_group"]
            template_name = settings["router_template"]
        except (KeyError, TypeError):
            raise RuntimeError(
                "Required vehicle provisioning configuration is missing."
            )

        group_id = self.get_host_group_id(group_name)
        template_id = self.get_template_id(template_name)

        interface = {
            "type": 2,
            "main": 1,
            "useip": 1,
            "ip": router_ip,
            "dns": "",
            "port": str(snmp["port"]),
            "details": {
                "version": int(snmp["version"]),
                "bulk": 1,
                "securityname": snmp["security_name"],
                "securitylevel": int(snmp["security_level"]),
                "authprotocol": int(snmp["auth_protocol"]),
                "privprotocol": int(snmp["priv_protocol"]),
                "authpassphrase": snmp["auth_passphrase"],
                "privpassphrase": snmp["priv_passphrase"],
            },
        }

        result = self._api("host.create", {
            "host": host_name,
            "name": visible_name,
            "groups": [{"groupid": group_id}],
            "templates": [{"templateid": template_id}],
            "interfaces": [interface],
        })

        host_ids = result.get("hostids", [])
        if not host_ids:
            raise ZabbixResponseError(
                "Host creation response does not contain hostids."
            )

        return host_ids[0]

    def get_agent_interface(self, host_id):
        interfaces = self._api("hostinterface.get", {
            "output": ["interfaceid", "type", "main"],
            "hostids": [host_id],
            "filter": {"type": 1, "main": 1},
        })

        if not interfaces:
            raise RuntimeError("Default Agent interface not found.")

        return interfaces[0]["interfaceid"]

    def get_or_create_agent_interface(
        self, host_id, ip_address, port="10050", tracker=None
    ):
        params = {
            "output": [
                "interfaceid", "hostid", "type", "useip",
                "ip", "dns", "port", "main",
            ],
            "hostids": [str(host_id)],
        }

        interfaces = self._api("hostinterface.get", params)
        if not isinstance(interfaces, list):
            raise ZabbixResponseError(
                "Agent interface query returned an invalid response."
            )

        expected_port = str(port)

        def matches(interface):
            return (
                str(interface.get("hostid")) == str(host_id)
                and str(interface.get("type")) == "1"
                and str(interface.get("useip")) == "1"
                and interface.get("ip") == ip_address
                and str(interface.get("port")) == expected_port
            )

        existing = [item for item in interfaces if matches(item)]
        if len(existing) > 1:
            raise RuntimeError(
                "Multiple matching Agent interfaces found; manual review required."
            )
        if existing:
            interface_id = existing[0].get("interfaceid")
            if interface_id is None or not str(interface_id).strip():
                raise ZabbixResponseError(
                    "Existing Agent interface has no valid interfaceid."
                )
            return str(interface_id).strip()

        agent_interfaces = [
            item for item in interfaces
            if str(item.get("type")) == "1"
        ]
        main_exists = any(
            str(item.get("main")) == "1"
            for item in agent_interfaces
        )

        create_params = {
            "hostid": str(host_id),
            "type": 1,
            "main": 0 if main_exists else 1,
            "useip": 1,
            "ip": ip_address,
            "dns": "",
            "port": expected_port,
        }

        try:
            result = self._api("hostinterface.create", create_params)
        except ZabbixConnectionError as error:
            self._raise_uncertain_interface_creation(
                host_id, ip_address, expected_port, tracker, params, error
            )

        interface_ids = (
            result.get("interfaceids")
            if isinstance(result, dict) else None
        )
        if (
            not isinstance(interface_ids, list)
            or len(interface_ids) != 1
            or interface_ids[0] is None
            or not str(interface_ids[0]).strip()
        ):
            error = ZabbixResponseError(
                "Interface creation response is ambiguous."
            )
            self._raise_uncertain_interface_creation(
                host_id, ip_address, expected_port, tracker, params, error
            )

        interface_id = str(interface_ids[0]).strip()
        if tracker is not None:
            tracker.register_created("interface", interface_id)

        return interface_id

    def _raise_uncertain_interface_creation(
        self, host_id, ip_address, port, tracker, query_params, original_error
    ):
        detail = "Ownership of a matching Interface cannot be proven."
        try:
            refreshed = self._api("hostinterface.get", query_params)
            if not isinstance(refreshed, list):
                detail = "Follow-up Interface query returned an invalid response."
            else:
                found = any(
                    str(item.get("hostid")) == str(host_id)
                    and str(item.get("type")) == "1"
                    and str(item.get("useip")) == "1"
                    and item.get("ip") == ip_address
                    and str(item.get("port")) == str(port)
                    for item in refreshed
                )
                if found:
                    detail = (
                        "A matching Interface exists, but ownership "
                        "cannot be proven."
                    )
                else:
                    detail = (
                        "No matching Interface was found; creation "
                        "outcome remains uncertain."
                    )
        except Exception as verification_error:
            detail = "Follow-up verification failed: %s" % verification_error

        reason = (
            "Manual review required for Agent Interface on Host '%s' "
            "(IP %s, port %s). %s"
            % (host_id, ip_address, port, detail)
        )
        if tracker is not None:
            tracker.mark_manual_review(
                reason,
                resource_type="interface",
                resource_id="%s:%s:%s" % (host_id, ip_address, port),
            )
        raise RuntimeError(reason) from original_error


    def verify_staged_host_for_rollback(self, vehicle_id, host_id, run_id):
        """
        تأیید مالکیت و وضعیت Host پیش از Rollback.
        فقط Host غیرفعال با UUID دقیق و عضویت انحصاری در Staging پذیرفته می‌شود.
        """
        import uuid

        vehicle_id = self._validate_vehicle_id(vehicle_id)
        try:
            run_id = str(uuid.UUID(str(run_id)))
        except (ValueError, TypeError, AttributeError):
            raise ValueError("Provisioning run_id must be a valid UUID.")

        host = self._find_host_by_run_marker(vehicle_id, run_id)
        if not isinstance(host, dict):
            raise RuntimeError(
                "Staged Host ownership could not be verified."
            )

        if str(host.get("hostid")) != str(host_id):
            raise RuntimeError("Staged Host ID does not match.")

        if str(host.get("status")) != "1":
            raise RuntimeError(
                "Host is not disabled; rollback is refused."
            )

        markers = [
            tag for tag in (host.get("tags") or [])
            if isinstance(tag, dict)
            and tag.get("tag") == "fleet_provisioning_run"
        ]
        if len(markers) != 1 or markers[0].get("value") != run_id:
            raise RuntimeError(
                "Provisioning ownership marker is not exclusive and exact."
            )

        staging_group_id = self.get_host_group_id("Fleet Provisioning")
        groups = {
            str(group.get("groupid"))
            for group in (host.get("groups") or [])
            if isinstance(group, dict) and group.get("groupid")
        }

        if groups != {str(staging_group_id)}:
            raise RuntimeError(
                "Host is not exclusively in the staging group; rollback is refused."
            )

        return {
            "verified": True,
            "host_id": str(host_id),
            "run_id": run_id,
            "status": "disabled",
            "staging_group_id": str(staging_group_id),
        }


    def delete_interface(self, interface_id):
        """حذف Interface فقط با شناسه ثبت‌شده و تأیید نتیجه."""
        interface_id = str(interface_id).strip()
        if not interface_id:
            raise ValueError("Interface ID is required.")

        original_error = None
        try:
            result = self._api("hostinterface.delete", [interface_id])
            ids = result.get("interfaceids") if isinstance(result, dict) else None
            if isinstance(ids, list) and [str(value) for value in ids] == [interface_id]:
                return {"interface_id": interface_id, "deleted": True}
            original_error = RuntimeError(
                "Interface deletion response is ambiguous."
            )
        except Exception as error:
            original_error = error

        try:
            remaining = self._api("hostinterface.get", {
                "output": ["interfaceid"],
                "interfaceids": [interface_id],
            })
            if not isinstance(remaining, list):
                raise RuntimeError("Interface deletion verification returned an invalid response.")
            if any(
                isinstance(item, dict)
                and str(item.get("interfaceid")) == interface_id
                for item in remaining
            ):
                raise RuntimeError("Interface still exists after deletion attempt.")
            return {
                "interface_id": interface_id,
                "deleted": True,
                "verified_after_ambiguous_response": True,
            }
        except Exception as verification_error:
            raise RuntimeError(
                "Interface deletion could not be verified; original error: %s; "
                "verification error: %s"
                % (original_error, verification_error)
            ) from original_error
