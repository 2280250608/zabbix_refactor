# -*- coding: utf-8 -*-
"""
مسئولیت: فراهم‌کردن نقطه ورود CLI برای HTTP Server داخلی.

وظایف:
- اجرای HTTP Server از طریق ماژول مستقل CLI
- فراهم‌کردن ورودی استاندارد برای systemd

وابستگی‌ها:
- interfaces.http.app

محدودیت‌ها:
- این فایل منطق HTTP یا احراز هویت را پیاده‌سازی نمی‌کند.
- اجرای سرور ممکن است درخواست‌های واقعی ACK را دریافت کند.
- این فایل به‌تنهایی هیچ درخواست ACK ارسال نمی‌کند.
"""

from interfaces.http.app import serve


def main():
    serve()


if __name__ == "__main__":
    main()
