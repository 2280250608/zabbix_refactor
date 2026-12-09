"""
مسئولیت: آزمون واحد دسترسی به Eventها و داده‌های اعلان در Zabbix.

وظایف:
- آزمون دریافت Problemهای فعال
- آزمون دریافت تاریخچه Eventها و اطلاعات ACK
- آزمون دریافت اطلاعات کاربران
- آزمون درخواست تأیید Event
- آزمون اعتبارسنجی ورودی‌ها و پاسخ‌های نامعتبر API

وابستگی‌ها: unittest، unittest.mock و ماژول‌های داخلی پروژه.
محدودیت: تمام درخواست‌ها با FakeClient شبیه‌سازی می‌شوند و هیچ ارتباط واقعی
با Zabbix یا عملیات تغییردهنده روی سرور انجام نمی‌شود.
"""

import unittest

from infrastructure.zabbix.exceptions import ZabbixResponseError
from infrastructure.zabbix.repositories.event_repository import EventRepository


class FakeClient:
    """شبیه‌ساز ساده ZabbixClient برای آزمون واحد."""

    def __init__(self, responses):
        self.responses = list(responses)
        self.calls = []

    def api_call(self, method, params):
        self.calls.append((method, params))

        if not self.responses:
            raise AssertionError("Unexpected API call: %s" % method)

        response = self.responses.pop(0)
        if isinstance(response, Exception):
            raise response

        return response


class EventRepositoryTests(unittest.TestCase):

    def test_get_active_problems_uses_problem_get(self):
        expected = [
            {
                "eventid": "9001",
                "objectid": "7001",
                "clock": "1795500000",
                "name": "Router unavailable",
                "severity": "4",
            }
        ]
        client = FakeClient([expected])
        repository = EventRepository(client=client)

        result = repository.get_active_problems(["7001"])

        self.assertEqual(result, expected)
        method, params = client.calls[0]
        self.assertEqual(method, "problem.get")
        self.assertEqual(params["objectids"], ["7001"])
        self.assertIn("eventid", params["output"])

    def test_get_active_problems_returns_empty_without_api_call(self):
        client = FakeClient([])
        repository = EventRepository(client=client)

        self.assertEqual(repository.get_active_problems([]), [])
        self.assertEqual(client.calls, [])

    def test_get_active_problems_rejects_invalid_response(self):
        repository = EventRepository(client=FakeClient([{}]))

        with self.assertRaises(ZabbixResponseError):
            repository.get_active_problems(["7001"])

    def test_get_events_requests_problem_history_and_acknowledgements(self):
        expected = [
            {
                "eventid": "9001",
                "objectid": "7001",
                "clock": "1795500000",
                "value": "1",
                "acknowledged": "1",
                "name": "Router reboot",
                "severity": "2",
                "r_eventid": "0",
                "acknowledges": [],
            }
        ]
        client = FakeClient([expected])
        repository = EventRepository(client=client)

        result = repository.get_events(["7001"])

        self.assertEqual(result, expected)
        method, params = client.calls[0]
        self.assertEqual(method, "event.get")
        self.assertEqual(params["source"], 0)
        self.assertEqual(params["object"], 0)
        self.assertEqual(params["objectids"], ["7001"])
        self.assertEqual(params["value"], 1)
        self.assertEqual(params["select_acknowledges"], "extend")
        self.assertEqual(params["sortorder"], "DESC")
        self.assertEqual(params["limit"], 10000)

    def test_get_events_can_include_resolved_events(self):
        client = FakeClient([[]])
        repository = EventRepository(client=client)

        self.assertEqual(
            repository.get_events(["7001"], include_resolved=True),
            [],
        )

        method, params = client.calls[0]
        self.assertEqual(method, "event.get")
        self.assertEqual(params["objectids"], ["7001"])
        self.assertNotIn("value", params)

    def test_get_events_rejects_invalid_include_resolved(self):
        repository = EventRepository(client=FakeClient([]))

        for invalid_value in (None, 0, 1, "true"):
            with self.subTest(include_resolved=invalid_value):
                with self.assertRaises(ValueError):
                    repository.get_events(
                        ["7001"],
                        include_resolved=invalid_value,
                    )

    def test_get_events_accepts_custom_limit(self):
        client = FakeClient([[]])
        repository = EventRepository(client=client)

        self.assertEqual(repository.get_events(["7001"], limit=50), [])
        self.assertEqual(client.calls[0][1]["limit"], 50)

    def test_get_events_rejects_invalid_limit(self):
        repository = EventRepository(client=FakeClient([]))

        for invalid_limit in (0, -1, True, "100"):
            with self.subTest(limit=invalid_limit):
                with self.assertRaises(ValueError):
                    repository.get_events(["7001"], limit=invalid_limit)

    def test_get_events_rejects_invalid_response(self):
        repository = EventRepository(client=FakeClient([{}]))

        with self.assertRaises(ZabbixResponseError):
            repository.get_events(["7001"])

    def test_get_users_uses_user_get(self):
        expected = [
            {
                "userid": "3",
                "username": "operator",
                "name": "Fleet",
                "surname": "Operator",
            }
        ]
        client = FakeClient([expected])
        repository = EventRepository(client=client)

        result = repository.get_users(["3"])

        self.assertEqual(result, expected)
        method, params = client.calls[0]
        self.assertEqual(method, "user.get")
        self.assertEqual(params["userids"], ["3"])
        self.assertIn("username", params["output"])

    def test_get_users_rejects_non_numeric_ids(self):
        repository = EventRepository(client=FakeClient([]))

        with self.assertRaises(ValueError):
            repository.get_users(["operator"])

    def test_get_users_returns_empty_without_api_call(self):
        client = FakeClient([])
        repository = EventRepository(client=client)

        self.assertEqual(repository.get_users([]), [])
        self.assertEqual(client.calls, [])

    def test_acknowledge_events_uses_explicit_acknowledge_action(self):
        client = FakeClient([{"eventids": ["9001", "9002"]}])
        repository = EventRepository(client=client)

        result = repository.acknowledge_events(["9001", "9002"])

        self.assertEqual(result, ["9001", "9002"])
        method, params = client.calls[0]
        self.assertEqual(method, "event.acknowledge")
        self.assertEqual(params["eventids"], ["9001", "9002"])
        self.assertEqual(params["action"], 1)

    def test_acknowledge_events_returns_empty_without_api_call(self):
        client = FakeClient([])
        repository = EventRepository(client=client)

        self.assertEqual(repository.acknowledge_events([]), [])
        self.assertEqual(client.calls, [])

    def test_acknowledge_events_rejects_non_numeric_ids(self):
        repository = EventRepository(client=FakeClient([]))

        with self.assertRaises(ValueError):
            repository.acknowledge_events(["invalid"])

    def test_acknowledge_events_rejects_empty_api_result(self):
        repository = EventRepository(
            client=FakeClient([{"eventids": []}])
        )

        with self.assertRaises(ZabbixResponseError):
            repository.acknowledge_events(["9001"])

    def test_duplicate_ids_are_removed(self):
        client = FakeClient([[]])
        repository = EventRepository(client=client)

        repository.get_active_problems(["7001", "7001", 7002])

        self.assertEqual(
            client.calls[0][1]["objectids"],
            ["7001", "7002"],
        )

    def test_invalid_empty_id_is_rejected(self):
        repository = EventRepository(client=FakeClient([]))

        with self.assertRaises(ValueError):
            repository.get_active_problems(["7001", ""])


if __name__ == "__main__":
    unittest.main()


from unittest.mock import Mock

# آزمون‌های Provider پیام‌رسان Bale؛ تمام درخواست‌های شبکه Mock هستند.
import json
from io import BytesIO
from unittest.mock import patch
from urllib.error import HTTPError, URLError

from infrastructure.notifications.providers.bale import (
    BaleProvider,
    BaleError,
)


class BaleProviderTests(unittest.TestCase):

    def make_provider(self):
        return BaleProvider(
            token="test-secret-token",
            chat_id="123456",
            api_base="https://example.invalid/bot",
        )

    @patch("infrastructure.notifications.providers.bale.urlopen")
    def test_send_message_returns_message_id(self, mocked_urlopen):
        response = Mock()
        response.read.return_value = json.dumps({
            "ok": True,
            "result": {"message_id": 789},
        }).encode("utf-8")
        response.__enter__ = Mock(return_value=response)
        response.__exit__ = Mock(return_value=False)
        mocked_urlopen.return_value = response

        provider = self.make_provider()
        result = provider.send_message("پیام آزمایشی")

        self.assertEqual(result, "789")
        request = mocked_urlopen.call_args.args[0]
        self.assertIn("/bottest-secret-token/sendMessage", request.full_url)

        payload = json.loads(request.data.decode("utf-8"))
        self.assertEqual(payload["chat_id"], "123456")
        self.assertEqual(payload["text"], "پیام آزمایشی")

    @patch("infrastructure.notifications.providers.bale.urlopen")
    def test_send_message_accepts_success_response(self, mocked_urlopen):
        response = Mock()
        response.read.return_value = b'{"success": true}'
        response.__enter__ = Mock(return_value=response)
        response.__exit__ = Mock(return_value=False)
        mocked_urlopen.return_value = response

        self.assertIsNone(self.make_provider().send_message("test"))

    @patch("infrastructure.notifications.providers.bale.urlopen")
    def test_send_message_rejects_provider_error(self, mocked_urlopen):
        response = Mock()
        response.read.return_value = b'{"ok": false}'
        response.__enter__ = Mock(return_value=response)
        response.__exit__ = Mock(return_value=False)
        mocked_urlopen.return_value = response

        with self.assertRaises(BaleError):
            self.make_provider().send_message("test")

    @patch("infrastructure.notifications.providers.bale.urlopen")
    def test_send_message_maps_http_error_without_secret(self, mocked_urlopen):
        mocked_urlopen.side_effect = HTTPError(
            "https://example.invalid",
            401,
            "Unauthorized",
            {},
            BytesIO(b"secret response"),
        )

        with self.assertRaises(BaleError) as context:
            self.make_provider().send_message("test")

        self.assertNotIn("test-secret-token", str(context.exception))
        self.assertNotIn("123456", str(context.exception))
        self.assertEqual(context.exception.failure_kind, "http_error")
        self.assertEqual(context.exception.http_status, 401)

    @patch("infrastructure.notifications.providers.bale.urlopen")
    def test_send_message_preserves_safe_provider_error_code(self, mocked_urlopen):
        response = Mock()
        response.read.return_value = b'{"ok": false, "error_code": 403}'
        response.__enter__ = Mock(return_value=response)
        response.__exit__ = Mock(return_value=False)
        mocked_urlopen.return_value = response

        with self.assertRaises(BaleError) as context:
            self.make_provider().send_message("test")

        self.assertEqual(context.exception.failure_kind, "api_rejected")
        self.assertEqual(context.exception.provider_error_code, "403")
        self.assertNotIn("test-secret-token", str(context.exception))
        self.assertNotIn("123456", str(context.exception))

    @patch("infrastructure.notifications.providers.bale.urlopen")
    def test_send_message_maps_connection_error(self, mocked_urlopen):
        mocked_urlopen.side_effect = URLError("connection failed")

        with self.assertRaises(BaleError):
            self.make_provider().send_message("test")

    @patch("infrastructure.notifications.providers.bale.urlopen")
    def test_send_message_rejects_invalid_json(self, mocked_urlopen):
        response = Mock()
        response.read.return_value = b"not-json"
        response.__enter__ = Mock(return_value=response)
        response.__exit__ = Mock(return_value=False)
        mocked_urlopen.return_value = response

        with self.assertRaises(BaleError):
            self.make_provider().send_message("test")

    def test_empty_message_is_rejected_without_network(self):
        with patch(
            "infrastructure.notifications.providers.bale.urlopen"
        ) as mocked_urlopen:
            with self.assertRaises(ValueError):
                self.make_provider().send_message(" ")

            mocked_urlopen.assert_not_called()

    def test_provider_name(self):
        self.assertEqual(self.make_provider().name, "bale")

    def test_invalid_configuration_is_rejected(self):
        with self.assertRaises(ValueError):
            BaleProvider("", "123")

        with self.assertRaises(ValueError):
            BaleProvider("token", "")

        with self.assertRaises(ValueError):
            BaleProvider("token", "123", api_base="http://example.invalid")
