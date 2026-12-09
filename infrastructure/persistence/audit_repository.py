"""
مسئولیت: ثبت و بازیابی سوابق Audit به‌شکل JSONL.
وظایف:
- افزودن رکوردهای مستقل و غیرقابل‌جایگزینی
- جلوگیری از تداخل نوشتن هم‌زمان پردازش‌ها
- بازیابی سوابق ثبت‌شده
وابستگی‌ها: کتابخانه استاندارد Python و fcntl در سیستم‌عامل‌های Unix.
محدودیت:
- مقادیر محرمانه مانند Token و Password در رکوردها پذیرفته نمی‌شوند.
- این Repository مسئول ارسال اعلان یا تغییر وضعیت Zabbix نیست.
"""

import fcntl
import json
import os
import threading
from datetime import datetime, timezone
from pathlib import Path


class AuditRepositoryError(RuntimeError):
    """خطای ثبت یا بازیابی سوابق Audit."""


class AuditRepository:
    FORBIDDEN_KEY_PARTS = (
        "token",
        "secret",
        "password",
        "credential",
        "private_key",
        "authpassphrase",
        "privpassphrase",
    )

    def __init__(self, path):
        self.path = Path(path).expanduser()
        self.lock_path = self.path.with_name(self.path.name + ".lock")
        self._thread_lock = threading.RLock()

    def _open_lock(self):
        """فایل قفل را با مجوز اختصاصی مالک باز می‌کند."""
        descriptor = os.open(
            str(self.lock_path),
            os.O_RDWR | os.O_CREAT | os.O_APPEND,
            0o600,
        )
        os.fchmod(descriptor, 0o600)
        return os.fdopen(descriptor, "a")

    @classmethod
    def _validate_record(cls, value, location="record"):
        if isinstance(value, dict):
            for key, item in value.items():
                normalized_key = str(key).lower()
                if any(
                    forbidden in normalized_key
                    for forbidden in cls.FORBIDDEN_KEY_PARTS
                ):
                    raise ValueError(
                        "Sensitive field is not allowed in audit records."
                    )
                cls._validate_record(item, location)
        elif isinstance(value, (list, tuple)):
            for item in value:
                cls._validate_record(item, location)

    def append(self, record):
        if not isinstance(record, dict):
            raise ValueError("Audit record must be a dictionary.")

        entry = dict(record)
        self._validate_record(entry)

        entry.setdefault(
            "recorded_at",
            datetime.now(timezone.utc).isoformat(),
        )

        try:
            serialized = json.dumps(
                entry,
                ensure_ascii=False,
                separators=(",", ":"),
            )

            self.path.parent.mkdir(parents=True, exist_ok=True)

            with self._thread_lock:
                with self._open_lock() as lock_handle:
                    fcntl.flock(lock_handle.fileno(), fcntl.LOCK_EX)
                    try:
                        descriptor = os.open(
                            str(self.path),
                            os.O_WRONLY | os.O_CREAT | os.O_APPEND,
                            0o600,
                        )
                        try:
                            with os.fdopen(descriptor, "a", encoding="utf-8") as handle:
                                handle.write(serialized + "\n")
                                handle.flush()
                                os.fsync(handle.fileno())
                        except Exception:
                            raise
                    finally:
                        fcntl.flock(
                            lock_handle.fileno(), fcntl.LOCK_UN
                        )

            return entry

        except (OSError, TypeError, ValueError):
            raise AuditRepositoryError(
                "Cannot append audit record."
            )

    def list_records(self, limit=None):
        if limit is not None:
            if isinstance(limit, bool) or not isinstance(limit, int) or limit < 1:
                raise ValueError("Audit limit must be a positive integer.")

        try:
            with self._thread_lock:
                with self._open_lock() as lock_handle:
                    fcntl.flock(lock_handle.fileno(), fcntl.LOCK_SH)
                    try:
                        if not self.path.exists():
                            return []

                        records = []
                        with self.path.open("r", encoding="utf-8") as handle:
                            for line_number, line in enumerate(handle, 1):
                                if not line.strip():
                                    continue
                                try:
                                    record = json.loads(line)
                                except ValueError:
                                    raise AuditRepositoryError(
                                        "Invalid audit JSON at line %d."
                                        % line_number
                                    )

                                if not isinstance(record, dict):
                                    raise AuditRepositoryError(
                                        "Invalid audit record at line %d."
                                        % line_number
                                    )
                                records.append(record)

                        return records[-limit:] if limit else records
                    finally:
                        fcntl.flock(
                            lock_handle.fileno(), fcntl.LOCK_UN
                        )

        except AuditRepositoryError:
            raise
        except OSError:
            raise AuditRepositoryError("Cannot read audit records.")
