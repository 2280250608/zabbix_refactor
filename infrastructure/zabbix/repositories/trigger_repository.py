"""
مسئولیت: دسترسی به Triggerهای Zabbix از طریق JSON-RPC.
وظایف: دریافت Triggerهای یک Host، ایجاد Trigger و به‌روزرسانی Trigger موجود.
وابستگی‌ها: ZabbixClient و ZabbixResponseError.
محدودیت: منطق تصمیم‌گیری، تطبیق تنظیمات و حذف Trigger در این Repository نیست.
"""

from infrastructure.zabbix.client import ZabbixClient
from infrastructure.zabbix.exceptions import (
    ZabbixConnectionError,
    ZabbixResponseError,
)


class TriggerRepository:
    def __init__(self, client=None, config=None):
        self.client = client or ZabbixClient(config=config)

    def _api(self, method, params):
        return self.client.api_call(method, params)

    def get_by_host(self, host_id, monitored=False):
        params = {
            "output": [
                "triggerid",
                "description",
                "expression",
                "priority",
                "status",
            ],
            "hostids": [str(host_id)],
            "expandExpression": True,
        }

        if monitored:
            params["monitored"] = True
            params["filter"] = {"status": 0}

        result = self._api("trigger.get", params)

        if not isinstance(result, list):
            raise ZabbixResponseError(
                "Trigger query returned an invalid response."
            )

        return result

    def get_fleet_alert_triggers(self, host_ids):
        """
        دریافت Triggerهای اختصاصی هشدار ناوگان بر اساس Host و تگ.
        این متد فقط خواندنی است و هیچ تغییری در Zabbix ایجاد نمی‌کند.
        """
        from domain.alerts.policies import ALERT_KEYS

        normalized_ids = []
        seen_ids = set()

        for host_id in host_ids or []:
            value = str(host_id).strip()
            if value and value not in seen_ids:
                normalized_ids.append(value)
                seen_ids.add(value)

        if not normalized_ids:
            return {}

        descriptions = [
            "Fleet: Router rebooted during current day",
            "Fleet: Router boot belongs to previous day",
        ]

        params = {
            "output": [
                "triggerid",
                "description",
                "priority",
                "status",
            ],
            "hostids": normalized_ids,
            "filter": {
                "description": descriptions,
            },
            "selectHosts": [
                "hostid",
                "host",
                "name",
            ],
            "selectTags": "extend",
        }

        result = self._api("trigger.get", params)

        if not isinstance(result, list):
            raise ZabbixResponseError(
                "Fleet alert trigger query returned an invalid response."
            )

        mapped = {}

        for trigger in result:
            if not isinstance(trigger, dict):
                continue

            trigger_id = str(trigger.get("triggerid") or "").strip()
            if not trigger_id:
                continue

            alert_type = None
            for tag in trigger.get("tags") or []:
                if (
                    isinstance(tag, dict)
                    and tag.get("tag") == "fleet_alert_type"
                    and tag.get("value") in ALERT_KEYS
                ):
                    alert_type = tag["value"]
                    break

            if not alert_type:
                continue

            for host in trigger.get("hosts") or []:
                if not isinstance(host, dict):
                    continue

                host_id = str(host.get("hostid") or "").strip()
                if not host_id:
                    continue

                mapped[(host_id, alert_type)] = {
                    "triggerid": trigger_id,
                    "host": host.get("host"),
                    "host_name": host.get("name"),
                }

        return mapped

    def _mark_trigger_creation_uncertain(
        self, host_id, description, expression, tracker, original_error
    ):
        detail = "Ownership of a matching Trigger cannot be proven."
        if host_id is not None:
            try:
                existing = self.get_by_host(host_id)
                matches = [
                    item for item in existing
                    if isinstance(item, dict)
                    and item.get("description") == description
                    and item.get("expression") == expression
                ]
                detail = (
                    "A matching Trigger was found; ownership cannot be proven."
                    if matches else
                    "No matching Trigger was found; creation outcome remains uncertain."
                )
            except Exception as verification_error:
                detail = "Follow-up verification failed: %s" % verification_error

        reason = (
            "Manual review required for Trigger %r on Host %r. %s"
            % (description, host_id, detail)
        )
        if tracker is not None:
            tracker.mark_manual_review(
                reason, resource_type="trigger", resource_id=description
            )
        raise RuntimeError(reason) from original_error

    def create(
        self, description, expression, priority, status,
        tracker=None, host_id=None,
    ):
        params = {
            "description": description,
            "expression": expression,
            "priority": int(priority),
            "status": int(status),
        }
        try:
            result = self._api("trigger.create", params)
        except ZabbixConnectionError as error:
            self._mark_trigger_creation_uncertain(
                host_id, description, expression, tracker, error
            )

        ids = result.get("triggerids") if isinstance(result, dict) else None
        if (
            not isinstance(ids, list) or len(ids) != 1
            or ids[0] is None or not str(ids[0]).strip()
        ):
            error = ZabbixResponseError(
                "Trigger creation response is ambiguous."
            )
            if host_id is None and tracker is None:
                raise error
            self._mark_trigger_creation_uncertain(
                host_id, description, expression, tracker, error
            )

        trigger_id = str(ids[0]).strip()
        if tracker is not None:
            tracker.register_created("trigger", trigger_id)
        return trigger_id

    def update(self, trigger_id, fields):
        params = {"triggerid": str(trigger_id)}
        params.update(fields)

        result = self._api("trigger.update", params)
        ids = result.get("triggerids", []) if isinstance(result, dict) else []

        if not ids:
            raise ZabbixResponseError(
                "Trigger update response does not contain triggerids."
            )

        return ids[0]


    def delete_trigger(self, trigger_id):
        """حذف Trigger فقط با شناسه ثبت‌شده و تأیید نتیجه."""
        trigger_id = str(trigger_id).strip()
        if not trigger_id:
            raise ValueError("Trigger ID is required.")

        original_error = None
        try:
            result = self._api("trigger.delete", [trigger_id])
            ids = result.get("triggerids") if isinstance(result, dict) else None
            if isinstance(ids, list) and [str(value) for value in ids] == [trigger_id]:
                return {"trigger_id": trigger_id, "deleted": True}
            original_error = RuntimeError(
                "Trigger deletion response is ambiguous."
            )
        except Exception as error:
            original_error = error

        try:
            remaining = self._api("trigger.get", {
                "output": ["triggerid"],
                "triggerids": [trigger_id],
            })
            if not isinstance(remaining, list):
                raise RuntimeError("Trigger deletion verification returned an invalid response.")
            if any(
                isinstance(item, dict)
                and str(item.get("triggerid")) == trigger_id
                for item in remaining
            ):
                raise RuntimeError("Trigger still exists after deletion attempt.")
            return {
                "trigger_id": trigger_id,
                "deleted": True,
                "verified_after_ambiguous_response": True,
            }
        except Exception as verification_error:
            raise RuntimeError(
                "Trigger deletion could not be verified; original error: %s; "
                "verification error: %s"
                % (original_error, verification_error)
            ) from original_error
