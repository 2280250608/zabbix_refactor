"""
مسئولیت: تعریف خطاهای اختصاصی ارتباط با Zabbix.
وظایف: تفکیک خطای اتصال، احراز هویت، پاسخ JSON-RPC و ساختار پاسخ.
وابستگی‌ها: فقط کتابخانه استاندارد Python.
محدودیت: اطلاعات احراز هویت نباید در متن خطاها قرار گیرد.
"""


class ZabbixError(RuntimeError):
    """خطای عمومی Zabbix."""


class ZabbixConnectionError(ZabbixError):
    """خطا در برقراری ارتباط با Zabbix."""


class ZabbixAuthenticationError(ZabbixError):
    """خطا در احراز هویت Zabbix."""


class ZabbixAPIError(ZabbixError):
    """خطای اعلام‌شده توسط JSON-RPC API."""

    def __init__(self, method, code=None, message=None, data=None):
        self.method = method
        self.code = code
        self.message = message
        self.data = data

        details = ["Zabbix API request failed", "method=%s" % method]

        if code is not None:
            details.append("code=%s" % code)
        if message:
            details.append("message=%s" % message)
        if data:
            details.append("data=%s" % data)

        super().__init__("; ".join(details))


class ZabbixResponseError(ZabbixError):
    """پاسخ دریافتی از API معتبر نیست."""
