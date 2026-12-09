# -*- coding: utf-8 -*-
"""
مسئولیت: راه‌اندازی HTTP Server داخلی سامانه Fleet Monitoring.

وظایف:
- ساخت سرویس تأیید هشدار از Composition Root
- ثبت Handler مسیرهای HTTP
- محدودکردن Listener به آدرس 127.0.0.1
- مدیریت خاتمه کنترل‌شده سرور

وابستگی‌ها:
- کتابخانه استاندارد http.server و signal
- app.core.container
- interfaces.http.routes.notifications

محدودیت‌ها:
- این سرور برای دسترسی مستقیم عمومی طراحی نشده است.
- احراز هویت کاربر زبیکس توسط کنترلر PHP انجام می‌شود.
- راه‌اندازی سرور به‌تنهایی هیچ ACK یا Trapper ارسال نمی‌کند.
"""

import signal
import threading
from http.server import ThreadingHTTPServer

from app.core.container import build_http_services
from infrastructure.logging.setup import setup_logging
from interfaces.http.routes.notifications import (
    create_notification_handler,
)


HTTP_HOST = "127.0.0.1"
HTTP_PORT = 8765


def create_server(host=HTTP_HOST, port=HTTP_PORT):
    """سرور HTTP را با Handler و وابستگی‌های واقعی پروژه می‌سازد."""
    if host != "127.0.0.1":
        raise ValueError("HTTP server must bind to 127.0.0.1.")

    (
        acknowledgement_service,
        report_service,
        fleet_service,
        alerts_history_service,
        notification_service,
        vehicle_management_service,
    ) = build_http_services()

    handler = create_notification_handler(
        acknowledgement_service,
        report_service,
        fleet_service,
        alerts_history_service,
        notification_service,
        vehicle_management_service=vehicle_management_service,
    )

    return ThreadingHTTPServer((host, port), handler)


def serve():
    """اجرای سرور و مدیریت SIGTERM و SIGINT."""
    setup_logging()
    server = create_server()

    def request_shutdown(signum, frame):
        threading.Thread(
            target=server.shutdown,
            daemon=True,
        ).start()

    signal.signal(signal.SIGTERM, request_shutdown)
    signal.signal(signal.SIGINT, request_shutdown)

    try:
        server.serve_forever(poll_interval=0.5)
    finally:
        server.server_close()


if __name__ == "__main__":
    serve()
