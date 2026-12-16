"""
مسئولیت: خواندن داده‌های موردنیاز ارزیابی سلامت از Zabbix.
وظایف: دریافت Host، Trigger فعال، Itemهای فعال و تاریخچه ICMP.
وابستگی‌ها: ZabbixClient.
محدودیت: فقط عملیات خواندنی انجام می‌دهد و هیچ تنظیمی را تغییر نمی‌دهد.
"""

from infrastructure.zabbix.client import ZabbixClient


class HealthRepository:
    def __init__(self, client=None):
        self.client = client or ZabbixClient()

    def _api(self, method, params):
        return self.client.api_call(method, params)

    def get_host(self, host_id):
        hosts = self._api("host.get", {
            "output": ["hostid", "host", "name"],
            "hostids": [str(host_id)],
        })
        if not hosts:
            raise ValueError("Zabbix host not found: " + str(host_id))
        return hosts[0]

    def get_host_by_name(self, host_name):
        hosts = self._api("host.get", {
            "output": ["hostid", "host", "name"],
            "filter": {"host": [str(host_name)]},
        })
        if not hosts:
            raise ValueError(
                "Zabbix Host not found for vehicle: " + str(host_name)
            )
        if len(hosts) != 1:
            raise ValueError(
                "Expected one Zabbix Host for vehicle: " + str(host_name)
            )
        return hosts[0]

    def get_active_triggers(self, host_id, minimum_severity):
        triggers = self._api("trigger.get", {
            "output": [
                "triggerid", "description", "priority",
                "value", "status", "lastchange",
            ],
            "hostids": [str(host_id)],
            "filter": {"value": 1, "status": 0},
            "expandDescription": True,
        })

        return [
            trigger for trigger in triggers
            if int(trigger.get("priority", 0)) >= int(minimum_severity)
        ]

    def get_host_items(self, host_id):
        return self._api("item.get", {
            "output": [
                "itemid", "name", "key_", "lastvalue",
                "lastclock", "state", "status",
            ],
            "hostids": [str(host_id)],
            "filter": {"status": 0},
        })

    def get_history(self, item_id, limit=3, history_type=3):
        return self._api("history.get", {
            "output": ["clock", "value"],
            "history": int(history_type),
            "itemids": [str(item_id)],
            "sortfield": "clock",
            "sortorder": "DESC",
            "limit": int(limit),
        }) or []
