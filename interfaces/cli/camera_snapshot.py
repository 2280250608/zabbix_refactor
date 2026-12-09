"""فرمان خط فرمان Worker مستقل Snapshot دوربین‌ها."""

import argparse
import logging
import signal
import threading

from infrastructure.logging.setup import setup_logging
from workers.camera_snapshot.scheduler import CameraSnapshotScheduler
from workers.camera_snapshot.worker import CameraSnapshotWorker


def build_parser():
    parser = argparse.ArgumentParser(
        description="Fleet camera snapshot worker"
    )
    parser.add_argument(
        "--once",
        action="store_true",
        help="Run one camera snapshot cycle.",
    )
    parser.add_argument(
        "--interval",
        type=int,
        help="Seconds between continuous cycles.",
    )
    return parser


def main(argv=None):
    args = build_parser().parse_args(argv)
    setup_logging()

    logger = logging.getLogger("fleet_monitoring.camera_snapshot.cli")

    if args.interval is not None and args.interval <= 0:
        raise SystemExit("--interval must be greater than zero.")

    worker = CameraSnapshotWorker()

    if args.once:
        results = worker.run_once()
        failed = sum(1 for result in results if "error" in result)
        logger.info(
            "Camera snapshot one-shot finished; results=%d failed=%d",
            len(results),
            failed,
        )
        return 1 if failed else 0

    scheduler = CameraSnapshotScheduler(
        worker=worker,
        interval=args.interval,
    )

    stop_event = threading.Event()

    def request_stop(signum, frame):
        logger.info(
            "Received signal %s; stopping camera snapshot scheduler.",
            signum,
        )
        stop_event.set()

    signal.signal(signal.SIGTERM, request_stop)
    signal.signal(signal.SIGINT, request_stop)

    scheduler.run_forever(stop_event=stop_event)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
