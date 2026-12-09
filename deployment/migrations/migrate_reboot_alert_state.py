"""
مسئولیت: انتقال امن فایل وضعیت هشدارهای Reboot و Overnight از پروژه قدیمی.
وظایف:
- اعتبارسنجی ساختار فایل مبدأ
- شبیه‌سازی انتقال بدون نوشتن
- انتقال دقیق بایت‌های فایل با حفظ تمام فیلدها
- جلوگیری از بازنویسی مقصد موجود
- بررسی یکسان بودن فایل مبدأ و مقصد پس از انتقال
وابستگی‌ها: کتابخانه استاندارد Python.
محدودیت:
- فایل مبدأ فقط خوانده می‌شود و هرگز تغییر یا حذف نمی‌شود.
- اجرای واقعی فقط با تأیید صریح امکان‌پذیر است.
- این اسکریپت هیچ ارتباطی با Zabbix ندارد.
"""

import argparse
import hashlib
import json
import os
import stat
import sys
from pathlib import Path


SOURCE = Path(
    "/opt/zabbix-monitoring/dashboard/router_reboot_alerts.json"
)
DESTINATION = Path(
    "/opt/zabbix-monitoring-2/run/router_reboot_alerts.json"
)
CONFIRMATION = "MIGRATE REBOOT ALERT STATE"


def sha256(data):
    return hashlib.sha256(data).hexdigest()


def inspect_source():
    if not SOURCE.exists() or not SOURCE.is_file():
        raise RuntimeError("Source state file does not exist or is not a file.")

    if SOURCE.is_symlink():
        raise RuntimeError("Symbolic-link source is not accepted.")

    source_bytes = SOURCE.read_bytes()
    data = json.loads(source_bytes.decode("utf-8"))

    if not isinstance(data, dict):
        raise RuntimeError("Source JSON root must be an object.")

    vehicles = data.get("vehicles")
    if not isinstance(vehicles, dict):
        raise RuntimeError("Source vehicles field must be an object.")

    invalid = [
        vehicle_id
        for vehicle_id, record in vehicles.items()
        if not isinstance(record, dict)
    ]
    if invalid:
        raise RuntimeError("Source contains invalid vehicle records.")

    return source_bytes, data


def dry_run(source_bytes, data):
    print("MODE: DRY-RUN")
    print("Source:", SOURCE)
    print("Destination:", DESTINATION)
    print("Source SHA256:", sha256(source_bytes))
    print("Vehicle records:", len(data["vehicles"]))
    print("Top-level fields:", ", ".join(sorted(data.keys())))
    print("Destination exists:", DESTINATION.exists())

    if DESTINATION.exists():
        raise RuntimeError(
            "Destination already exists. No overwrite is permitted."
        )

    if not DESTINATION.parent.is_dir():
        raise RuntimeError("Destination directory does not exist.")

    if not os.access(DESTINATION.parent, os.W_OK):
        raise RuntimeError("Destination directory is not writable.")

    print("DRY-RUN RESULT: PASS")
    print("No files were created or modified.")


def apply_migration(source_bytes, data):
    if DESTINATION.exists():
        raise RuntimeError(
            "Destination already exists. Migration aborted without overwrite."
        )

    if not DESTINATION.parent.is_dir():
        raise RuntimeError("Destination directory does not exist.")

    current_source = SOURCE.read_bytes()
    if sha256(current_source) != sha256(source_bytes):
        raise RuntimeError("Source changed after inspection. Migration aborted.")

    flags = os.O_WRONLY | os.O_CREAT | os.O_EXCL
    if hasattr(os, "O_NOFOLLOW"):
        flags |= os.O_NOFOLLOW

    descriptor = None
    try:
        descriptor = os.open(str(DESTINATION), flags, 0o600)

        with os.fdopen(descriptor, "wb") as handle:
            descriptor = None
            handle.write(source_bytes)
            handle.flush()
            os.fsync(handle.fileno())

        destination_bytes = DESTINATION.read_bytes()

        if sha256(destination_bytes) != sha256(source_bytes):
            raise RuntimeError("Destination verification failed.")

        verified = json.loads(destination_bytes.decode("utf-8"))
        if verified != data:
            raise RuntimeError("Destination JSON content does not match source.")

        directory_fd = os.open(str(DESTINATION.parent), os.O_RDONLY)
        try:
            os.fsync(directory_fd)
        finally:
            os.close(directory_fd)

        source_after = SOURCE.read_bytes()
        if sha256(source_after) != sha256(source_bytes):
            raise RuntimeError("Source file changed during migration.")

    except Exception:
        if descriptor is not None:
            os.close(descriptor)
        try:
            DESTINATION.unlink()
        except FileNotFoundError:
            pass
        raise

    print("MIGRATION RESULT: PASS")
    print("Vehicle records copied:", len(data["vehicles"]))
    print("Source SHA256:", sha256(source_bytes))
    print("Destination SHA256:", sha256(destination_bytes))
    print("Source file unchanged: YES")
    print("Destination:", DESTINATION)
    print("Destination permissions: 0600")


def main():
    parser = argparse.ArgumentParser(
        description="انتقال امن وضعیت هشدارهای Reboot و Overnight"
    )
    parser.add_argument(
        "--apply",
        action="store_true",
        help="اجرای انتقال واقعی؛ نیازمند تأیید صریح",
    )
    parser.add_argument(
        "--confirm",
        default="",
        help="عبارت تأیید برای اجرای انتقال واقعی",
    )
    args = parser.parse_args()

    try:
        source_bytes, data = inspect_source()

        if not args.apply:
            if args.confirm:
                raise RuntimeError("--confirm requires --apply.")
            dry_run(source_bytes, data)
            return 0

        if args.confirm != CONFIRMATION:
            raise RuntimeError(
                "Invalid confirmation. Required phrase: "
                + CONFIRMATION
            )

        apply_migration(source_bytes, data)
        return 0

    except Exception as exc:
        print("MIGRATION ERROR:", str(exc), file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
