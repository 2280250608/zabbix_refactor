"""
مسئولیت: دسترسی و مدیریت Itemهای Host در Zabbix.

وظایف:
- جست‌وجوی Item بر اساس Host و key_
- استفاده مجدد از Item موجود
- ساخت Item معمولی با Interface
- ساخت و اعتبارسنجی Trapper Item بدون Interface

وابستگی‌ها:
- ZabbixClient
- ZabbixResponseError

محدودیت:
- Itemهای موجود را تغییر نمی‌دهد.
- Drift سایر مشخصات Item در این مرحله اصلاح نمی‌شود.
- Trapper Item عمداً بدون interfaceid ساخته می‌شود.
"""

from infrastructure.zabbix.client import ZabbixClient
from infrastructure.zabbix.exceptions import ZabbixResponseError


class ItemRepository:
    def __init__(self, client=None, config=None):
        self.client = client or ZabbixClient(config=config)

    def _api(self, method, params):
        return self.client.api_call(method, params)

    def get_item(self, host_id, key):
        results = self._api("item.get", {
            "output": ["itemid", "name", "key_"],
            "hostids": [str(host_id)],
            "filter": {"key_": [key]},
        })

        if not results:
            return None

        return results[0]

    def ensure_item(
        self,
        host_id,
        interface_id,
        name,
        key,
        item_type,
        interval,
        history,
        value_type=3,
        status=0,
    ):
        existing = self.get_item(host_id, key)

        if existing:
            return existing["itemid"]

        result = self._api("item.create", {
            "hostid": str(host_id),
            "interfaceid": str(interface_id),
            "name": name,
            "type": item_type,
            "key_": key,
            "value_type": value_type,
            "delay": interval,
            "history": history,
            "status": status,
        })

        item_ids = result.get("itemids", []) if isinstance(result, dict) else []
        if not item_ids:
            raise ZabbixResponseError(
                "Item creation response does not contain itemids."
            )

        return item_ids[0]

    def ensure_trapper_item(
        self,
        host_id,
        name,
        key,
        value_type=3,
        description="",
        history="30d",
        trends="365d",
    ):
        results = self._api("item.get", {
            "output": [
                "itemid",
                "name",
                "key_",
                "type",
                "value_type",
            ],
            "hostids": [str(host_id)],
            "filter": {"key_": [key]},
        })

        if results:
            existing = results[0]

            if str(existing.get("type")) != "2":
                raise RuntimeError(
                    "Existing health item has incompatible type: %s" % key
                )

            if str(existing.get("value_type")) != str(value_type):
                raise RuntimeError(
                    "Existing health item has incompatible value_type: %s"
                    % key
                )

            return existing["itemid"], False

        result = self._api("item.create", {
            "hostid": str(host_id),
            "name": name,
            "key_": key,
            "type": 2,
            "value_type": value_type,
            "description": description,
            "history": history,
            "trends": trends,
        })

        item_ids = result.get("itemids", []) if isinstance(result, dict) else []
        if not item_ids:
            raise ZabbixResponseError(
                "Trapper item creation response does not contain itemids."
            )

        return item_ids[0], True
