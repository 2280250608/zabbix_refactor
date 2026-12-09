"""
مسئولیت: پیاده‌سازی ارائه‌دهنده اعلان Bale.

وظایف:
- اعتبارسنجی تنظیمات اتصال
- ارسال پیام متنی به Bale Bot API
- استخراج شناسه پیام از پاسخ موفق
- تبدیل خطاهای ارتباطی و پاسخ نامعتبر به BaleError

وابستگی‌ها:
- NotificationProvider
- کتابخانه استاندارد Python

محدودیت‌ها:
- تنظیمات Token و Chat ID باید از بیرون به سازنده تزریق شوند.
- این کلاس فایل تنظیمات یا Secret را مدیریت نمی‌کند.
- هیچ پیام خودکاری ارسال نمی‌شود؛ ارسال فقط با send_message انجام می‌شود.
- اطلاعات احراز هویت در پیام خطا قرار نمی‌گیرند.
"""

import json
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

from infrastructure.notifications.provider import NotificationProvider


class BaleError(RuntimeError):
    """خطای ساختاریافته و بدون اطلاعات حساس در ارتباط با Bale."""

    def __init__(
        self,
        message,
        failure_kind="provider_error",
        http_status=None,
        provider_error_code=None,
    ):
        super().__init__(message)
        self.failure_kind = failure_kind
        self.http_status = (
            http_status
            if isinstance(http_status, int) and not isinstance(http_status, bool)
            else None
        )
        self.provider_error_code = (
            str(provider_error_code)[:64]
            if isinstance(provider_error_code, (str, int))
            and not isinstance(provider_error_code, bool)
            and str(provider_error_code).strip()
            and len(str(provider_error_code)) <= 64
            and all(c.isalnum() or c in "._-" for c in str(provider_error_code))
            else None
        )


class BaleProvider(NotificationProvider):
    API_BASE = "https://tapi.bale.ai/bot"
    DEFAULT_TIMEOUT = 15

    def __init__(
        self,
        token,
        chat_id,
        timeout=DEFAULT_TIMEOUT,
        api_base=API_BASE,
    ):
        if not isinstance(token, str) or not token.strip():
            raise ValueError("Bale token must not be empty.")

        if not isinstance(chat_id, (str, int)) or not str(chat_id).strip():
            raise ValueError("Bale chat_id must not be empty.")

        if (
            isinstance(timeout, bool)
            or not isinstance(timeout, (int, float))
            or timeout <= 0
        ):
            raise ValueError("timeout must be a positive number.")

        if not isinstance(api_base, str) or not api_base.startswith("https://"):
            raise ValueError("Bale API base must use HTTPS.")

        self._token = token.strip()
        self._chat_id = str(chat_id).strip()
        self._timeout = timeout
        self._api_base = api_base.rstrip("/")

    @property
    def name(self):
        return "bale"

    def send_message(self, message):
        if not isinstance(message, str) or not message.strip():
            raise ValueError("message must not be empty.")

        url = "%s%s/sendMessage" % (self._api_base, self._token)

        payload = json.dumps({
            "chat_id": self._chat_id,
            "text": message,
        }, ensure_ascii=False).encode("utf-8")

        request = Request(
            url,
            data=payload,
            headers={"Content-Type": "application/json"},
            method="POST",
        )

        try:
            with urlopen(request, timeout=self._timeout) as response:
                raw_body = response.read()

        except HTTPError as exc:
            raise BaleError(
                "Bale API returned an HTTP error.",
                failure_kind="http_error",
                http_status=exc.code,
            ) from None
        except (URLError, TimeoutError, OSError):
            raise BaleError(
                "Unable to connect to Bale API.",
                failure_kind="connection_error",
            ) from None

        try:
            result = json.loads(raw_body.decode("utf-8"))
        except (UnicodeDecodeError, ValueError, TypeError):
            raise BaleError(
                "Bale API returned an invalid response.",
                failure_kind="invalid_response",
            ) from None

        if not isinstance(result, dict):
            raise BaleError(
                "Bale API returned an invalid response.",
                failure_kind="invalid_response",
            )

        if result.get("ok") is not True and result.get("success") is not True:
            raise BaleError(
                "Bale API rejected the message.",
                failure_kind="api_rejected",
                provider_error_code=result.get("error_code"),
            )

        message_data = result.get("result")
        if not isinstance(message_data, dict):
            message_data = {}

        message_id = message_data.get("message_id")
        if message_id is None:
            message_id = result.get("message_id")

        return str(message_id) if message_id is not None else None
