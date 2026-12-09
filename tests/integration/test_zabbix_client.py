"""
مسئولیت: آزمون یکپارچگی کلاینت Zabbix.
وظایف:
- بررسی ساخت و ارسال درخواست JSON-RPC
- بررسی احراز هویت و عدم ارسال Token در apiinfo.version
- بررسی پردازش پاسخ موفق و خطاهای API
- بررسی خطاهای HTTP، اتصال و JSON نامعتبر
وابستگی‌ها: unittest، unittest.mock و ZabbixClient.
محدودیت: ارتباط HTTP کاملاً شبیه‌سازی می‌شود و هیچ درخواست واقعی ارسال نمی‌شود.
"""

import json
import unittest
import urllib.error
from unittest.mock import patch

from infrastructure.zabbix.client import ZabbixClient
from infrastructure.zabbix.exceptions import (
    ZabbixAPIError,
    ZabbixAuthenticationError,
    ZabbixConnectionError,
    ZabbixResponseError,
)


class FakeHTTPResponse:
    """پاسخ HTTP شبیه‌سازی‌شده."""

    def __init__(self, payload):
        self.payload = payload

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc_value, traceback):
        return False

    def read(self):
        if isinstance(self.payload, bytes):
            return self.payload
        return json.dumps(self.payload).encode("utf-8")


class ZabbixClientIntegrationTests(unittest.TestCase):

    def setUp(self):
        self.config = {
            "zabbix": {
                "api_url": "http://zabbix.test/zabbix/api_jsonrpc.php",
                "token_file": "/not-used-in-mocked-tests",
            }
        }
        self.client = ZabbixClient(config=self.config, timeout=7)

    @patch("infrastructure.zabbix.client.urllib.request.urlopen")
    def test_api_info_version_does_not_require_authentication(self, urlopen):
        urlopen.return_value = FakeHTTPResponse({
            "jsonrpc": "2.0",
            "result": "6.0.49",
            "id": 1,
        })

        result = self.client.api_call("apiinfo.version", {})

        self.assertEqual(result, "6.0.49")
        request = urlopen.call_args.args[0]
        payload = json.loads(request.data.decode("utf-8"))

        self.assertEqual(payload["method"], "apiinfo.version")
        self.assertNotIn("auth", payload)
        self.assertEqual(request.full_url, self.config["zabbix"]["api_url"])
        self.assertEqual(urlopen.call_args.kwargs["timeout"], 7)

    @patch("infrastructure.zabbix.client.get_token")
    @patch("infrastructure.zabbix.client.urllib.request.urlopen")
    def test_authenticated_request_contains_token(
        self, urlopen, get_token
    ):
        get_token.return_value = "TEST_TOKEN_NOT_REAL"

        urlopen.return_value = FakeHTTPResponse({
            "jsonrpc": "2.0",
            "result": [{"hostid": "10648"}],
            "id": 1,
        })

        result = self.client.api_call(
            "host.get",
            {"filter": {"host": ["1050"]}},
        )

        self.assertEqual(result, [{"hostid": "10648"}])
        get_token.assert_called_once_with(self.config)

        request = urlopen.call_args.args[0]
        payload = json.loads(request.data.decode("utf-8"))

        self.assertEqual(payload["auth"], "TEST_TOKEN_NOT_REAL")
        self.assertEqual(payload["method"], "host.get")
        self.assertEqual(payload["id"], 1)
        self.assertEqual(
            request.get_header("Content-type"),
            "application/json-rpc",
        )

    @patch("infrastructure.zabbix.client.get_token")
    @patch("infrastructure.zabbix.client.urllib.request.urlopen")
    def test_get_host_id_returns_host_id(self, urlopen, get_token):
        get_token.return_value = "TEST_TOKEN"

        urlopen.return_value = FakeHTTPResponse({
            "jsonrpc": "2.0",
            "result": [{"hostid": "10648"}],
            "id": 1,
        })

        self.assertEqual(self.client.get_host_id("1050"), "10648")

        payload = json.loads(
            urlopen.call_args.args[0].data.decode("utf-8")
        )
        self.assertEqual(payload["method"], "host.get")
        self.assertEqual(
            payload["params"]["filter"]["host"],
            ["1050"],
        )

    @patch("infrastructure.zabbix.client.get_token")
    @patch("infrastructure.zabbix.client.urllib.request.urlopen")
    def test_empty_host_search_returns_none(self, urlopen, get_token):
        get_token.return_value = "TEST_TOKEN"
        urlopen.return_value = FakeHTTPResponse({
            "jsonrpc": "2.0",
            "result": [],
            "id": 1,
        })

        self.assertIsNone(self.client.get_host_id("9999"))

    @patch("infrastructure.zabbix.client.get_token")
    @patch("infrastructure.zabbix.client.urllib.request.urlopen")
    def test_api_error_is_converted_to_zabbix_api_error(
        self, urlopen, get_token
    ):
        get_token.return_value = "TEST_TOKEN"
        urlopen.return_value = FakeHTTPResponse({
            "jsonrpc": "2.0",
            "error": {
                "code": -32602,
                "message": "Invalid params.",
                "data": "Invalid host filter.",
            },
            "id": 1,
        })

        with self.assertRaises(ZabbixAPIError) as context:
            self.client.api_call("host.get", {})

        self.assertEqual(context.exception.method, "host.get")
        self.assertEqual(context.exception.code, -32602)

    @patch("infrastructure.zabbix.client.urllib.request.urlopen")
    def test_invalid_json_is_rejected(self, urlopen):
        urlopen.return_value = FakeHTTPResponse(b"not-json")

        with self.assertRaises(ZabbixResponseError):
            self.client.api_call("apiinfo.version", {})

    @patch("infrastructure.zabbix.client.urllib.request.urlopen")
    def test_missing_result_is_rejected(self, urlopen):
        urlopen.return_value = FakeHTTPResponse({
            "jsonrpc": "2.0",
            "id": 1,
        })

        with self.assertRaises(ZabbixResponseError):
            self.client.api_call("apiinfo.version", {})

    @patch("infrastructure.zabbix.client.urllib.request.urlopen")
    def test_http_authentication_error_is_converted(self, urlopen):
        urlopen.side_effect = urllib.error.HTTPError(
            "http://zabbix.test",
            401,
            "Unauthorized",
            {},
            None,
        )

        with self.assertRaises(ZabbixAuthenticationError):
            self.client.api_call("apiinfo.version", {})

    @patch("infrastructure.zabbix.client.urllib.request.urlopen")
    def test_http_server_error_is_converted(self, urlopen):
        urlopen.side_effect = urllib.error.HTTPError(
            "http://zabbix.test",
            500,
            "Internal Server Error",
            {},
            None,
        )

        with self.assertRaises(ZabbixConnectionError):
            self.client.api_call("apiinfo.version", {})

    @patch("infrastructure.zabbix.client.urllib.request.urlopen")
    def test_connection_error_is_converted(self, urlopen):
        urlopen.side_effect = urllib.error.URLError("connection refused")

        with self.assertRaises(ZabbixConnectionError):
            self.client.api_call("apiinfo.version", {})

    def test_empty_method_is_rejected_before_http_request(self):
        with patch(
            "infrastructure.zabbix.client.urllib.request.urlopen"
        ) as urlopen:
            with self.assertRaises(ValueError):
                self.client.api_call("", {})

            urlopen.assert_not_called()


if __name__ == "__main__":
    unittest.main()
