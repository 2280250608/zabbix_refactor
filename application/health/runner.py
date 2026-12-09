"""
مسئولیت: اجرای چرخه کامل ارزیابی و ارسال سلامت یک خودرو.
وظایف: اعتبارسنجی شناسه، قفل هم‌زمانی، ارزیابی و ارسال Trapper.
وابستگی‌ها: HealthService، HealthRepository و HealthSender.
محدودیت: دایرکتوری run باید از قبل وجود داشته باشد؛ قفل بین Processها مشترک است.
"""

import fcntl
import os

from application.health.service import HealthService
from infrastructure.zabbix.health_sender import HealthSender
from infrastructure.zabbix.repositories.health_repository import HealthRepository


class HealthRunner:
    def __init__(
        self, service=None, repository=None, sender=None, lock_dir=None
    ):
        self.repository = repository or HealthRepository()
        self.service = service or HealthService(repository=self.repository)
        self.sender = sender or HealthSender()
        self.lock_dir = lock_dir or os.path.join(
            os.path.dirname(os.path.dirname(os.path.dirname(
                os.path.abspath(__file__)
            ))),
            "run",
        )

    def evaluate_vehicle_read_only(self, vehicle_id):
        """
        ارزیابی Health بدون اجرای zabbix_sender.
        قفل مشترک با مسیر ارسال حفظ می‌شود تا دو چرخه هم‌زمان نشوند.
        """
        vehicle_id = str(vehicle_id).strip()
        if not vehicle_id.isdigit():
            raise ValueError("Invalid vehicle ID: " + vehicle_id)

        if not os.path.isdir(self.lock_dir):
            raise FileNotFoundError(
                "Health lock directory not found: " + self.lock_dir
            )

        lock_path = os.path.join(
            self.lock_dir, "vehicle_%s.lock" % vehicle_id
        )
        fd = os.open(lock_path, os.O_CREAT | os.O_RDWR, 0o660)

        try:
            try:
                fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
            except BlockingIOError:
                return {"busy": True, "vehicle_id": vehicle_id}

            host = self.repository.get_host_by_name(vehicle_id)
            result = self.service.evaluate_vehicle(host["hostid"])

            return {
                "busy": False,
                "vehicle_id": vehicle_id,
                "host_id": host["hostid"],
                "result": result,
                "sent": False,
            }
        finally:
            try:
                fcntl.flock(fd, fcntl.LOCK_UN)
            finally:
                os.close(fd)

    def process_vehicle(self, vehicle_id):
        vehicle_id = str(vehicle_id).strip()
        if not vehicle_id.isdigit():
            raise ValueError("Invalid vehicle ID: " + vehicle_id)

        if not os.path.isdir(self.lock_dir):
            raise FileNotFoundError(
                "Health lock directory not found: " + self.lock_dir
            )

        lock_path = os.path.join(
            self.lock_dir, "vehicle_%s.lock" % vehicle_id
        )
        fd = os.open(lock_path, os.O_CREAT | os.O_RDWR, 0o660)

        try:
            try:
                fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
            except BlockingIOError:
                return {"busy": True, "vehicle_id": vehicle_id}

            host = self.repository.get_host_by_name(vehicle_id)
            result = self.service.evaluate_vehicle(host["hostid"])
            self.sender.send_vehicle_health(vehicle_id, result)

            return {
                "busy": False,
                "vehicle_id": vehicle_id,
                "host_id": host["hostid"],
                "result": result,
            }
        finally:
            try:
                fcntl.flock(fd, fcntl.LOCK_UN)
            finally:
                os.close(fd)


def process_vehicle_health(vehicle_id):
    """رابط تابعی برای اجرای استاندارد Health Runner."""
    return HealthRunner().process_vehicle(vehicle_id)
