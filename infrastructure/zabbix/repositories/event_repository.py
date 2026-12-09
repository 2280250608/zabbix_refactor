"""
مسئولیت: دسترسی یکپارچه به Problemها و Eventهای مرتبط با هشدارهای ناوگان در Zabbix.

وظایف:
- دریافت Problemهای فعال بر اساس Trigger ID
- دریافت تاریخچه Eventها همراه با اطلاعات تأیید (Acknowledgement)
- دریافت اطلاعات کاربران Zabbix برای نمایش هویت تأییدکننده
- ارسال درخواست تأیید Event از طریق Zabbix API

وابستگی‌ها:
- ZabbixClient
- ZabbixResponseError

محدودیت‌ها:
- این Repository منطق تشخیص نوع هشدار یا تصمیم‌گیری درباره مجاز بودن تأیید را اجرا نمی‌کند.
- متد acknowledge_events فقط هنگام فراخوانی صریح، درخواست تغییردهنده ارسال می‌کند.
- هیچ اطلاعات احراز هویت یا Secret در خروجی‌ها ثبت نمی‌شود.
"""

from infrastructure.zabbix.client import ZabbixClient
from infrastructure.zabbix.exceptions import ZabbixResponseError


class EventRepository:
    def __init__(self, client=None, config=None):
        self.client = client or ZabbixClient(config=config)

    def _api(self, method, params):
        return self.client.api_call(method, params)

    @staticmethod
    def _normalize_ids(values, field_name):
        if values is None:
            return []

        if not isinstance(values, (list, tuple, set)):
            values = [values]

        result = []
        for value in values:
            value = str(value).strip()
            if not value:
                raise ValueError("%s contains an empty ID." % field_name)
            if value not in result:
                result.append(value)

        return result

    def get_active_problems(self, trigger_ids):
        """Problemهای فعال Triggerهای مشخص‌شده را برمی‌گرداند."""
        trigger_ids = self._normalize_ids(trigger_ids, "trigger_ids")
        if not trigger_ids:
            return []

        result = self._api("problem.get", {
            "output": [
                "eventid",
                "objectid",
                "clock",
                "name",
                "severity",
            ],
            "objectids": trigger_ids,
        })

        if not isinstance(result, list):
            raise ZabbixResponseError(
                "Active problem query returned an invalid response."
            )

        return result

    def get_events(self, trigger_ids, limit=10000, include_resolved=False):
        """
        تاریخچه Eventهای Trigger را همراه با ACKها می‌خواند.

        به‌صورت پیش‌فرض فقط Problem Eventها دریافت می‌شوند.
        با include_resolved=True، Eventهای بازیابی‌شده نیز خوانده می‌شوند
        تا عملیات ACK نیمه‌تمام پس از بسته‌شدن Problem قابل بازیابی باشد.
        خروجی خام برای پردازش در لایه Application حفظ می‌شود.
        """
        if not isinstance(include_resolved, bool):
            raise ValueError("include_resolved must be a boolean.")
        trigger_ids = self._normalize_ids(trigger_ids, "trigger_ids")
        if not trigger_ids:
            return []

        if isinstance(limit, bool) or not isinstance(limit, int) or limit < 1:
            raise ValueError("limit must be a positive integer.")

        params = {
            "output": [
                "eventid",
                "objectid",
                "clock",
                "value",
                "acknowledged",
                "name",
                "severity",
                "r_eventid",
            ],
            "source": 0,
            "object": 0,
            "objectids": trigger_ids,
            "sortfield": ["clock", "eventid"],
            "sortorder": "DESC",
            "limit": limit,
            "select_acknowledges": "extend",
        }

        if not include_resolved:
            params["value"] = 1

        result = self._api("event.get", params)

        if not isinstance(result, list):
            raise ZabbixResponseError(
                "Event query returned an invalid response."
            )

        return result

    def get_users(self, user_ids):
        """اطلاعات پایه کاربران را برای شناسه‌های مشخص‌شده دریافت می‌کند."""
        user_ids = self._normalize_ids(user_ids, "user_ids")
        if not user_ids:
            return []

        if any(not user_id.isdigit() for user_id in user_ids):
            raise ValueError("user_ids must contain numeric IDs only.")

        result = self._api("user.get", {
            "output": [
                "userid",
                "username",
                "name",
                "surname",
            ],
            "userids": user_ids,
        })

        if not isinstance(result, list):
            raise ZabbixResponseError(
                "User query returned an invalid response."
            )

        return result

    def acknowledge_events(self, event_ids):
        """
        Eventها را در Zabbix تأیید می‌کند.

        این متد فقط با فراخوانی صریح اجرا می‌شود.
        action=1 مطابق API زبیکس برای عملیات Acknowledge است.
        """
        event_ids = self._normalize_ids(event_ids, "event_ids")
        if not event_ids:
            return []

        if any(not event_id.isdigit() for event_id in event_ids):
            raise ValueError("event_ids must contain numeric IDs only.")

        result = self._api("event.acknowledge", {
            "eventids": event_ids,
            "action": 1,
        })

        acknowledged_ids = (
            result.get("eventids", [])
            if isinstance(result, dict)
            else []
        )

        if not isinstance(acknowledged_ids, list):
            raise ZabbixResponseError(
                "Event acknowledgement response is invalid."
            )

        if not acknowledged_ids:
            raise ZabbixResponseError(
                "Event acknowledgement response contains no eventids."
            )

        return [str(event_id) for event_id in acknowledged_ids]
