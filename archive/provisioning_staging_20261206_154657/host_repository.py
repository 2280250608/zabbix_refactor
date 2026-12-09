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
from infrastructure.zabbix.exceptions import ZabbixResponseError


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
        self, host_id, ip_address, port="10050"
    ):
        interfaces = self._api("hostinterface.get", {
            "output": [
                "interfaceid", "type", "ip", "port", "main"
            ],
            "hostids": [host_id],
        })

        for interface in interfaces:
            if (
                str(interface.get("type")) == "1"
                and interface.get("ip") == ip_address
            ):
                return interface["interfaceid"]

        agent_interfaces = [
            interface
            for interface in interfaces
            if str(interface.get("type")) == "1"
        ]

        main_exists = any(
            str(interface.get("main")) == "1"
            for interface in agent_interfaces
        )

        result = self._api("hostinterface.create", {
            "hostid": host_id,
            "type": 1,
            "main": 0 if main_exists else 1,
            "useip": 1,
            "ip": ip_address,
            "dns": "",
            "port": str(port),
        })

        interface_ids = result.get("interfaceids", [])
        if not interface_ids:
            raise ZabbixResponseError(
                "Interface creation response does not contain interfaceids."
            )

        return interface_ids[0]
