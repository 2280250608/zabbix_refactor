"""
مسئولیت: ذخیره‌سازی کنترل‌شده و اتمیک داده‌های JSON.
وظایف:
- خواندن و نوشتن فایل JSON
- به‌روزرسانی اتمیک اطلاعات
- جلوگیری از تداخل هم‌زمان پردازش‌ها با قفل فایل
وابستگی‌ها: کتابخانه استاندارد Python و fcntl در سیستم‌عامل‌های Unix.
محدودیت:
- مسیر فایل باید توسط لایه فراخواننده تعیین شود.
- فایل JSON خراب به‌عنوان داده معتبر پذیرفته نمی‌شود.
- این کلاس مسئول ثبت Audit یا نگهداری Secret نیست.
"""

import copy
import fcntl
import json
import os
import tempfile
import threading
from pathlib import Path


class PersistenceError(RuntimeError):
    """خطای خواندن یا نوشتن داده پایدار."""


class JSONStore:
    def __init__(self, path, file_mode=0o600):
        self.path = Path(path).expanduser()
        self.lock_path = self.path.with_name(self.path.name + ".lock")
        self.file_mode = file_mode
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

    def _read_unlocked(self, default=None):
        if not self.path.exists():
            return copy.deepcopy(default)

        try:
            with self.path.open("r", encoding="utf-8") as handle:
                return json.load(handle)
        except (OSError, ValueError, TypeError):
            raise PersistenceError(
                "Cannot read valid JSON data from persistence file."
            )

    def _write_unlocked(self, data):
        try:
            serialized = json.dumps(
                data,
                ensure_ascii=False,
                indent=2,
                sort_keys=True,
            )
        except (TypeError, ValueError):
            raise PersistenceError(
                "Persistence data is not JSON serializable."
            )

        temporary_path = None

        try:
            self.path.parent.mkdir(parents=True, exist_ok=True)

            descriptor, temporary_name = tempfile.mkstemp(
                prefix=self.path.name + ".",
                suffix=".tmp",
                dir=str(self.path.parent),
            )
            temporary_path = Path(temporary_name)

            with os.fdopen(descriptor, "w", encoding="utf-8") as handle:
                os.fchmod(handle.fileno(), self.file_mode)
                handle.write(serialized)
                handle.write("\n")
                handle.flush()
                os.fsync(handle.fileno())

            os.replace(str(temporary_path), str(self.path))
            temporary_path = None

            directory_fd = os.open(str(self.path.parent), os.O_RDONLY)
            try:
                os.fsync(directory_fd)
            finally:
                os.close(directory_fd)

        except (OSError, TypeError, ValueError):
            raise PersistenceError(
                "Cannot write persistence file atomically."
            )
        finally:
            if temporary_path is not None:
                try:
                    temporary_path.unlink()
                except OSError:
                    pass

    def _locked(self):
        """قفل مشترک بین Threadها و Processها را فراهم می‌کند."""
        class LockContext:
            def __init__(inner_self, store):
                inner_self.store = store
                inner_self.handle = None

            def __enter__(inner_self):
                inner_self.store._thread_lock.acquire()
                try:
                    inner_self.store.lock_path.parent.mkdir(
                        parents=True, exist_ok=True
                    )
                    inner_self.handle = inner_self.store._open_lock()
                    fcntl.flock(inner_self.handle.fileno(), fcntl.LOCK_EX)
                    return inner_self
                except Exception:
                    if inner_self.handle is not None:
                        inner_self.handle.close()
                    inner_self.store._thread_lock.release()
                    raise

            def __exit__(inner_self, exc_type, exc_value, traceback):
                try:
                    if inner_self.handle is not None:
                        fcntl.flock(
                            inner_self.handle.fileno(), fcntl.LOCK_UN
                        )
                        inner_self.handle.close()
                finally:
                    inner_self.store._thread_lock.release()

        return LockContext(self)

    def read(self, default=None):
        try:
            with self._locked():
                return self._read_unlocked(default)
        except PersistenceError:
            raise
        except OSError:
            raise PersistenceError("Cannot lock persistence file.")

    def write(self, data):
        try:
            with self._locked():
                self._write_unlocked(data)
        except PersistenceError:
            raise
        except OSError:
            raise PersistenceError("Cannot lock persistence file.")

    def update(self, updater, default=None):
        """
        تغییر داده را در یک ناحیه قفل‌شده انجام می‌دهد.

        updater باید داده جدید را برگرداند. اگر updater خطا دهد،
        فایل اصلی بدون تغییر باقی می‌ماند.
        """
        if not callable(updater):
            raise TypeError("Updater must be callable.")

        try:
            with self._locked():
                current = self._read_unlocked(default)
                updated = updater(copy.deepcopy(current))
                self._write_unlocked(updated)
                return copy.deepcopy(updated)
        except PersistenceError:
            raise
        except OSError:
            raise PersistenceError("Cannot update persistence file.")
