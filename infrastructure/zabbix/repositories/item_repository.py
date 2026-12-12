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
from infrastructure.zabbix.exceptions import (
    ZabbixConnectionError,
    ZabbixResponseError,
)


class ItemRepository:
    def __init__(self, client=None, config=None):
        self.client = client or ZabbixClient(config=config)

    def _api(self, method, params):
        return self.client.api_call(method, params)

    def get_item(self, host_id, key):
        """جست‌وجوی دقیق Item؛ کلید تکراری خطای صریح است."""
        results = self._api("item.get", {
            "output": ["itemid", "name", "key_"],
            "hostids": [str(host_id)],
            "filter": {"key_": [key]},
        })

        if not isinstance(results, list):
            raise ZabbixResponseError(
                "Item query returned an invalid response."
            )

        if not results:
            return None

        if len(results) != 1:
            raise RuntimeError(
                "Expected exactly one Item for key '%s' on Host '%s'; found %d."
                % (key, host_id, len(results))
            )

        item_id = results[0].get("itemid")
        if not item_id:
            raise ZabbixResponseError(
                "Item query result does not contain itemid."
            )

        return results[0]

    def _mark_manual_review(self, tracker, reason, host_id, key):
        if tracker is not None:
            tracker.mark_manual_review(
                reason,
                resource_type="item",
                resource_id=None,
            )

    def _raise_uncertain_creation(
        self, host_id, key, tracker, original_error
    ):
        try:
            existing = self.get_item(host_id, key)
            if existing:
                detail = (
                    "A matching Item exists, but ownership cannot be proven."
                )
            else:
                detail = (
                    "No matching Item was found; creation outcome remains "
                    "uncertain."
                )
        except Exception as verification_error:
            detail = (
                "Follow-up verification failed: %s"
                % verification_error
            )

        reason = (
            "Manual review required for Item key '%s' on Host '%s'. %s"
            % (key, host_id, detail)
        )
        self._mark_manual_review(tracker, reason, host_id, key)

        raise RuntimeError(reason) from original_error

    def _create_item(self, params, host_id, key, tracker=None):
        try:
            result = self._api("item.create", params)
        except ZabbixConnectionError as error:
            self._raise_uncertain_creation(
                host_id, key, tracker, error
            )

        item_ids = (
            result.get("itemids")
            if isinstance(result, dict) else None
        )

        if (
            not isinstance(item_ids, list)
            or len(item_ids) != 1
            or item_ids[0] is None
            or not str(item_ids[0]).strip()
        ):
            reason = (
                "Item creation response is ambiguous for key '%s' "
                "on Host '%s'; manual review required."
                % (key, host_id)
            )
            self._mark_manual_review(tracker, reason, host_id, key)
            raise ZabbixResponseError(reason)

        item_id = str(item_ids[0]).strip()
        if tracker is not None:
            tracker.register_created("item", item_id)

        return item_id

    def update_item_key(self, item_id, new_key):
        """تغییر کلید Item موجود بدون حذف یا ساخت مجدد آن."""
        item_id = str(item_id).strip()
        if not item_id or not new_key:
            raise ValueError("Item ID and new key are required.")

        result = self._api("item.update", {
            "itemid": item_id,
            "key_": str(new_key),
        })
        ids = result.get("itemids") if isinstance(result, dict) else None
        if not isinstance(ids, list) or item_id not in [str(x) for x in ids]:
            raise ZabbixResponseError(
                "Item key update response could not be verified."
            )

        current = self._api("item.get", {
            "output": ["itemid", "key_"],
            "itemids": [item_id],
        })
        if (
            not isinstance(current, list)
            or len(current) != 1
            or str(current[0].get("key_")) != str(new_key)
        ):
            raise ZabbixResponseError(
                "Item key update verification failed."
            )
        return item_id

    def ensure_icmp_item(
        self, host_id, interface_id, name, key, legacy_key,
        item_type, interval, history, value_type=3, status=0,
        tracker=None,
    ):
        """استفاده مجدد از کلید جدید یا مهاجرت درجا از کلید قدیمی."""
        current = self.get_item(host_id, key)
        legacy = self.get_item(host_id, legacy_key)

        if current and legacy:
            raise RuntimeError(
                "Both legacy and current ICMP Items exist on Host %s; "
                "manual review required." % host_id
            )

        if current:
            return current["itemid"]

        if legacy:
            return self.update_item_key(legacy["itemid"], key)

        return self._create_item({
            "hostid": str(host_id),
            "interfaceid": str(interface_id),
            "name": name,
            "type": item_type,
            "key_": key,
            "value_type": value_type,
            "delay": interval,
            "history": history,
            "status": status,
        }, host_id, key, tracker)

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
        tracker=None,
    ):
        existing = self.get_item(host_id, key)

        if existing:
            return existing["itemid"]

        return self._create_item({
            "hostid": str(host_id),
            "interfaceid": str(interface_id),
            "name": name,
            "type": item_type,
            "key_": key,
            "value_type": value_type,
            "delay": interval,
            "history": history,
            "status": status,
        }, host_id, key, tracker)

    def ensure_trapper_item(
        self,
        host_id,
        name,
        key,
        value_type=3,
        description="",
        history="30d",
        trends="365d",
        tracker=None,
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

        if not isinstance(results, list):
            raise ZabbixResponseError(
                "Trapper Item query returned an invalid response."
            )

        if len(results) > 1:
            raise RuntimeError(
                "Duplicate Item key '%s' on Host '%s'; found %d."
                % (key, host_id, len(results))
            )

        if results:
            existing = results[0]

            if not isinstance(existing, dict) or not existing.get("itemid"):
                raise ZabbixResponseError(
                    "Existing trapper Item has no valid itemid."
                )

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

        item_id = self._create_item({
            "hostid": str(host_id),
            "name": name,
            "key_": key,
            "type": 2,
            "value_type": value_type,
            "description": description,
            "history": history,
            "trends": trends,
        }, host_id, key, tracker)

        return item_id, True


    def delete_item(self, item_id):
        """حذف Item فقط با شناسه ثبت‌شده و تأیید نتیجه."""
        item_id = str(item_id).strip()
        if not item_id:
            raise ValueError("Item ID is required.")

        original_error = None
        try:
            result = self._api("item.delete", [item_id])
            ids = result.get("itemids") if isinstance(result, dict) else None
            if isinstance(ids, list) and [str(value) for value in ids] == [item_id]:
                return {"item_id": item_id, "deleted": True}
            original_error = RuntimeError(
                "Item deletion response is ambiguous."
            )
        except Exception as error:
            original_error = error

        try:
            remaining = self._api("item.get", {
                "output": ["itemid"],
                "itemids": [item_id],
            })
            if not isinstance(remaining, list):
                raise RuntimeError("Item deletion verification returned an invalid response.")
            if any(
                isinstance(item, dict)
                and str(item.get("itemid")) == item_id
                for item in remaining
            ):
                raise RuntimeError("Item still exists after deletion attempt.")
            return {
                "item_id": item_id,
                "deleted": True,
                "verified_after_ambiguous_response": True,
            }
        except Exception as verification_error:
            raise RuntimeError(
                "Item deletion could not be verified; original error: %s; "
                "verification error: %s"
                % (original_error, verification_error)
            ) from original_error
