"""
مسئولیت: ارائه فرمان خط فرمان برای اجرای Health.
وظایف:
- اجرای یک چرخه یا زمان‌بندی پیوسته Health
- پشتیبانی از توقف امن با SIGTERM و SIGINT
- حفظ حالت فقط‌خواندنی به‌عنوان حالت پیش‌فرض
- فعال‌سازی ارسال Trapper فقط با گزینه صریح --send
وابستگی‌ها: HealthScheduler و تنظیمات Health.
محدودیت:
- این فرمان سرویس systemd نصب یا مدیریت نمی‌کند.
- گزینه --send موجب نوشتن داده در Zabbix می‌شود.
"""

import argparse
import logging
import signal
import threading

from infrastructure.configuration.health import load_health_config
from infrastructure.logging.setup import setup_logging
from workers.health.periodic_worker import PeriodicHealthWorker
from workers.health.scheduler import HealthScheduler


def build_parser():
    parser = argparse.ArgumentParser(
        description="Fleet Monitoring Health worker"
    )
    parser.add_argument(
        "--once",
        action="store_true",
        help="اجرای فقط یک چرخه Health",
    )
    parser.add_argument(
        "--interval",
        type=int,
        help="فاصله بین چرخه‌ها بر حسب ثانیه",
    )
    parser.add_argument(
        "--send",
        action="store_true",
        help="ارسال صریح مقادیر Health به Zabbix",
    )
    return parser


def main(argv=None):
    args = build_parser().parse_args(argv)
    setup_logging()
    logger = logging.getLogger("fleet_monitoring.health.cli")

    if args.interval is not None and args.interval <= 0:
        raise SystemExit("--interval must be greater than zero.")

    config = load_health_config()

    if args.interval is not None:
        config["health"]["evaluation_interval"] = args.interval

    worker = PeriodicHealthWorker()

    if args.once:
        results = worker.run_once(send=args.send)
        failed = sum(1 for item in results if "error" in item)

        logger.info(
            "Health one-shot finished; total=%d failed=%d mode=%s",
            len(results),
            failed,
            "send" if args.send else "read-only",
        )
        return 1 if failed else 0

    stop_event = threading.Event()

    def request_stop(signum, frame):
        logger.info("Received signal %s; stopping Health scheduler.", signum)
        stop_event.set()

    signal.signal(signal.SIGTERM, request_stop)
    signal.signal(signal.SIGINT, request_stop)

    scheduler = HealthScheduler(
        worker=worker,
        config=config,
        send=args.send,
    )

    scheduler.run_forever(stop_event=stop_event)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
