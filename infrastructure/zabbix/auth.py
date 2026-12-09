"""
مسئولیت: تأمین احراز هویت برای درخواست‌های Zabbix.
وظایف: دریافت Token از تنظیمات و فایل Secret.
وابستگی‌ها: configuration.loader و configuration.secrets.
محدودیت: Token در خروجی، خطا یا Log افشا نمی‌شود.
"""

from infrastructure.configuration.loader import load_config
from infrastructure.configuration.secrets import read_secret


def get_token(config=None):
    current_config = config if config is not None else load_config()

    try:
        token_file = current_config["zabbix"]["token_file"]
    except (KeyError, TypeError):
        raise RuntimeError("Zabbix token file is not configured.")

    return read_secret(token_file)
