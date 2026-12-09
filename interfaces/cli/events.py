# -*- coding: utf-8 -*-
"""
مسئولیت: ارائه فرمان مستقل خط فرمان برای پردازش هشدارهای Reboot و Overnight.

وظایف:
- اجرای یک چرخه با گزینه --once
- اجرای پیوسته با فاصله پیش‌فرض ۳۰ ثانیه
- امکان تغییر فاصله اجرا با --interval
- راه‌اندازی Logging مشترک پروژه
- مدیریت توقف امن با SIGTERM و SIGINT

وابستگی‌ها:
- workers.events.event_handler.RebootAlertWorker
- infrastructure.logging.setup.setup_logging
- کتابخانه استاندارد argparse، logging و signal

محدودیت‌ها:
- در حالت پیش‌فرض هیچ اعلانی ارسال نمی‌شود.
- ارسال هشدارهای معوق فقط با گزینه صریح --dispatch-pending درخواست می‌شود.
- ارسال به فعال‌بودن تنظیمات Bale و اعتبار Token و Chat ID وابسته است.
- این فرمان هیچ Eventای را در Zabbix تأیید نمی‌کند.
- هیچ داده‌ای در Zabbix نوشته نمی‌شود.
- مدیریت سرویس systemd خارج از مسئولیت این فرمان است.
"""

import argparse
import logging
import signal
import threading

from application.alerts.reboot_service import RebootAlertService
from application.notifications.reboot_dispatcher import (
    RebootAlertNotificationDispatcher,
)
from application.notifications.service import NotificationService
from infrastructure.configuration.loader import load_config
from infrastructure.logging.setup import setup_logging
from infrastructure.notifications.audit import NotificationAudit
from infrastructure.notifications.providers.bale import BaleProvider
from infrastructure.persistence.audit_repository import AuditRepository
from infrastructure.persistence.reboot_alert_state_repository import (
    RebootAlertStateRepository,
)
from workers.events.event_handler import RebootAlertWorker


def build_parser():
    """ساخت آرگومان‌های فرمان."""
    parser = argparse.ArgumentParser(
        description="Fleet Monitoring Reboot and Overnight Alert Worker"
    )
    parser.add_argument(
        "--once",
        action="store_true",
        help="اجرای فقط یک چرخه پردازش هشدار",
    )
    parser.add_argument(
        "--interval",
        type=float,
        default=30,
        help="فاصله بین چرخه‌ها بر حسب ثانیه (پیش‌فرض: ۳۰)",
    )
    parser.add_argument(
        "--dispatch-pending",
        action="store_true",
        help="ارسال صریح هشدارهای معوق؛ نیازمند فعال‌بودن تنظیمات Bale",
    )
    return parser


def main(argv=None):
    """اجرای فرمان پردازش هشدارها."""
    args = build_parser().parse_args(argv)

    if args.interval <= 0:
        raise SystemExit("--interval must be greater than zero.")

    setup_logging()
    logger = logging.getLogger("fleet_monitoring.events.cli")

    # یک Repository مشترک برای تشخیص هشدار و Dispatcher
    state_repository = RebootAlertStateRepository(
        path="run/router_reboot_alerts.json"
    )
    reboot_service = RebootAlertService(
        state_repository=state_repository
    )

    dispatcher = None

    if args.dispatch_pending:
        try:
            config = load_config()
        except Exception:
            logger.exception("Cannot load notification configuration.")
            return 1

        bale_config = (
            config.get("notifications", {}).get("bale", {})
            if isinstance(config.get("notifications"), dict)
            else {}
        )

        if not isinstance(bale_config, dict):
            logger.error("Bale configuration section is invalid.")
            return 1

        if bale_config.get("enabled") is not True:
            logger.error(
                "Pending dispatch rejected: Bale notifications are disabled."
            )
            return 1

        token = bale_config.get("token")
        chat_id = bale_config.get("chat_id")

        if not token or not chat_id:
            logger.error(
                "Pending dispatch rejected: Bale credentials are incomplete."
            )
            return 1

        try:
            provider = BaleProvider(
                token=str(token),
                chat_id=chat_id,
                timeout=bale_config.get("timeout", 15),
            )
            audit_repository = AuditRepository(
                "run/notification_audit.jsonl"
            )
            notification_audit = NotificationAudit(audit_repository)
            notification_service = NotificationService(
                provider=provider,
                audit=notification_audit,
            )
            dispatcher = RebootAlertNotificationDispatcher(
                state_repository=state_repository,
                notification_service=notification_service,
            )
        except Exception:
            logger.exception("Cannot initialize notification dispatcher.")
            return 1

    worker = RebootAlertWorker(
        service=reboot_service,
        dispatcher=dispatcher,
        interval_seconds=args.interval,
    )

    if args.once:
        try:
            result = worker.run_once()
        except Exception:
            logger.exception("Reboot alert one-shot execution failed")
            return 1

        logger.info(
            "Reboot alert one-shot finished; "
            "vehicles=%s detected=%s pending=%s active_problems=%s",
            result.get("vehicle_count", 0),
            result.get("detected_count", 0),
            result.get("pending_count", 0),
            result.get("active_problem_count", 0),
        )
        return 0

    stop_event = threading.Event()
    worker.stop_event = stop_event

    def request_stop(signum, frame):
        logger.info(
            "Received signal %s; stopping Reboot alert worker.",
            signum,
        )
        stop_event.set()

    signal.signal(signal.SIGTERM, request_stop)
    signal.signal(signal.SIGINT, request_stop)

    worker.run_forever()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
