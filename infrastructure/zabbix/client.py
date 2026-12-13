"""
مسئولیت: کلاینت واحد ارتباط با Zabbix JSON-RPC API.
وظایف: ارسال درخواست، مدیریت احراز هویت، کنترل پاسخ و یافتن Host.
وابستگی‌ها: configuration.loader، zabbix.auth و zabbix.exceptions.
محدودیت: سازگاری api_call، load_config و get_host_id برای مهاجرت تدریجی
حفظ شده است؛ این کلاینت فقط عملیات API را انجام می‌دهد.
"""

import json
import urllib.error
import urllib.request

from infrastructure.configuration.loader import load_config as _load_config
from infrastructure.zabbix.auth import get_token
from infrastructure.zabbix.request_metrics import track_api_call
from infrastructure.zabbix.exceptions import (
    ZabbixAPIError,
    ZabbixAuthenticationError,
    ZabbixConnectionError,
    ZabbixResponseError,
)


class ZabbixClient:
    def __init__(self, config=None, timeout=30):
        self.config = config if config is not None else load_config()
        self.timeout = timeout

        try:
            self.api_url = self.config["zabbix"]["api_url"]
        except (KeyError, TypeError):
            raise RuntimeError("Zabbix API URL is not configured.")

        self._token = None

    def _get_token(self):
        if self._token is None:
            self._token = get_token(self.config)
        return self._token

    @track_api_call
    def api_call(self, method, params):
        if not isinstance(method, str) or not method:
            raise ValueError("Zabbix API method must be a non-empty string.")

        payload = {
            "jsonrpc": "2.0",
            "method": method,
            "params": params,
            "id": 1,
        }

        if method != "apiinfo.version":
            payload["auth"] = self._get_token()

        request = urllib.request.Request(
            self.api_url,
            data=json.dumps(payload).encode("utf-8"),
            headers={"Content-Type": "application/json-rpc"},
        )

        try:
            with urllib.request.urlopen(
                request, timeout=self.timeout
            ) as response:
                raw_response = response.read().decode("utf-8")

        except urllib.error.HTTPError as error:
            if error.code in (401, 403):
                raise ZabbixAuthenticationError(
                    "Zabbix rejected the API request."
                )
            raise ZabbixConnectionError(
                "Zabbix HTTP request failed; status=%s" % error.code
            )

        except (urllib.error.URLError, TimeoutError, OSError):
            raise ZabbixConnectionError(
                "Cannot connect to Zabbix API."
            )

        try:
            result = json.loads(raw_response)
        except (ValueError, TypeError):
            raise ZabbixResponseError(
                "Zabbix returned invalid JSON."
            )

        if not isinstance(result, dict):
            raise ZabbixResponseError(
                "Zabbix returned an invalid response structure."
            )

        if "error" in result:
            error = result["error"]
            if not isinstance(error, dict):
                raise ZabbixResponseError(
                    "Zabbix returned an invalid error structure."
                )

            raise ZabbixAPIError(
                method=method,
                code=error.get("code"),
                message=error.get("message"),
                data=error.get("data"),
            )

        if "result" not in result:
            raise ZabbixResponseError(
                "Zabbix response does not contain a result."
            )

        return result["result"]

    def get_host_id(self, host_name):
        result = self.api_call("host.get", {
            "output": ["hostid", "host", "name"],
            "filter": {"host": [host_name]},
        })

        if not result:
            return None

        return result[0]["hostid"]


def api_call(method, params):
    """رابط سازگار با ماژول قبلی برای فراخوانی JSON-RPC."""
    return ZabbixClient().api_call(method, params)


def get_host_id(host_name):
    """رابط سازگار با ماژول قبلی برای یافتن شناسه Host."""
    return ZabbixClient().get_host_id(host_name)


def load_config():
    """رابط سازگار با ماژول قبلی برای دریافت تنظیمات."""
    return _load_config()
