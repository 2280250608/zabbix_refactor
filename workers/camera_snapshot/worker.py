"""
مسئولیت: بررسی مستقل Snapshot دوربین‌های خودرو و ارسال نتیجه به Zabbix.

ویژگی‌ها:
- دریافت فهرست خودروهای فعال مستقیماً از Host Group در Zabbix
- ساخت Trapper Item مستقل برای هر دوربین
- احراز هویت HTTP Digest
- بررسی ساختار JPEG
- هم‌زمانی محدود برای جلوگیری از فشار شبکه
- جداسازی خطای هر دوربین و هر خودرو
- عدم وابستگی به Health Worker یا پروژه قدیمی
"""

import json
import logging
import os
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path
from urllib.request import (
    HTTPDigestAuthHandler,
    HTTPPasswordMgrWithDefaultRealm,
    Request,
    build_opener,
)

from domain.vehicles.value_objects import VehicleNetworkConfig
from infrastructure.configuration.loader import load_config
from infrastructure.configuration.health import load_health_config
from application.health.evaluators.router import RouterEvaluator
from infrastructure.zabbix.repositories.health_repository import HealthRepository
from infrastructure.logging.setup import setup_logging
from infrastructure.zabbix.client import ZabbixClient
from infrastructure.zabbix.repositories.host_repository import HostRepository
from infrastructure.zabbix.repositories.item_repository import ItemRepository
from infrastructure.zabbix.trapper_sender import ZabbixTrapperSender


PROJECT_ROOT = Path(__file__).resolve().parents[2]
MAX_JPEG_BYTES = 10 * 1024 * 1024


def interval_seconds(value):
    """تبدیل بازه‌هایی مانند 5m، 60s و 1h به ثانیه."""
    import re

    if isinstance(value, int) and not isinstance(value, bool):
        if value > 0:
            return value
        raise ValueError("Camera interval must be positive.")

    if not isinstance(value, str):
        raise ValueError("Invalid camera snapshot interval.")

    match = re.fullmatch(r"\s*(\d+)\s*([smhd]?)\s*", value)
    if not match:
        raise ValueError("Unsupported camera snapshot interval.")

    amount = int(match.group(1))
    unit = match.group(2) or "s"
    multiplier = {"s": 1, "m": 60, "h": 3600, "d": 86400}[unit]

    result = amount * multiplier
    if result <= 0:
        raise ValueError("Camera interval must be positive.")
    return result


class CameraSnapshotWorker:
    def __init__(
        self,
        config=None,
        host_repository=None,
        item_repository=None,
        sender=None,
        opener_factory=build_opener,
        health_repository=None,
        health_config=None,
    ):
        setup_logging()
        self.logger = logging.getLogger(
            "fleet_monitoring.camera_snapshot.worker"
        )

        self.config = config if config is not None else load_config()
        self.camera = self.config.get("camera", {})

        if not isinstance(self.camera, dict):
            raise ValueError("Camera configuration is missing.")

        self.protocol = self.camera.get("protocol")
        self.snapshot_path = self.camera.get("snapshot_path")
        self.timeout = int(self.camera.get("request_timeout", 15))
        self.max_workers = int(self.camera.get("max_workers", 12))
        self.history = self.camera.get("history")
        self.credentials_file = self.camera.get("credentials_file")

        if self.protocol not in ("http", "https"):
            raise ValueError("Invalid camera protocol.")
        if (
            not isinstance(self.snapshot_path, str)
            or not self.snapshot_path.startswith("/")
            or self.snapshot_path.startswith("//")
        ):
            raise ValueError("Invalid camera snapshot path.")
        if self.timeout <= 0:
            raise ValueError("Camera request timeout must be positive.")
        if not 1 <= self.max_workers <= 64:
            raise ValueError("Camera max_workers must be between 1 and 64.")
        if not isinstance(self.history, str) or not self.history.strip():
            raise ValueError("Camera history is missing.")
        if not isinstance(self.credentials_file, str):
            raise ValueError("Camera credentials path is missing.")

        credentials_path = (
            PROJECT_ROOT / self.credentials_file
        ).resolve()

        if os.path.commonpath(
            [str(PROJECT_ROOT.resolve()), str(credentials_path)]
        ) != str(PROJECT_ROOT.resolve()):
            raise ValueError("Camera credentials path escapes project root.")

        self.credentials = self._load_credentials(credentials_path)
        self.opener_factory = opener_factory

        client = None
        if host_repository is None or item_repository is None:
            client = ZabbixClient(config=self.config)
            self.host_repository = host_repository or HostRepository(
                client=client, config=self.config
            )
            self.item_repository = item_repository or ItemRepository(
                client=client, config=self.config
            )
        else:
            self.host_repository = host_repository
            self.item_repository = item_repository

        self.health_repository = health_repository
        if self.health_repository is None and client is not None:
            self.health_repository = HealthRepository(client=client)

        self.health_config = (
            health_config
            if health_config is not None
            else load_health_config()
        )

        self.router_evaluator = (
            RouterEvaluator(self.health_repository)
            if self.health_repository is not None
            else None
        )

        self.sender = sender or ZabbixTrapperSender()

    @staticmethod
    def _load_credentials(path):
        if not path.is_file():
            raise ValueError("Camera credentials file does not exist.")

        try:
            with path.open("r", encoding="utf-8") as handle:
                data = json.load(handle)
        except (OSError, ValueError) as error:
            raise ValueError(
                "Camera credentials file is unreadable or invalid."
            ) from error

        if not isinstance(data, dict):
            raise ValueError("Camera credentials must be a JSON object.")

        username = data.get("username")
        password = data.get("password")

        if not isinstance(username, str) or not username:
            raise ValueError("Camera username is missing.")
        if not isinstance(password, str) or not password:
            raise ValueError("Camera password is missing.")

        return {"username": username, "password": password}

    def _router_status(self, host_id):
        """
        تعیین وضعیت روتر با همان RouterEvaluator مورد استفاده Health.
        خطای دریافت اطلاعات به معنی unknown است؛ در این حالت Snapshot
        همچنان بررسی می‌شود تا Ping نامطمئن باعث حذف بررسی دوربین نشود.
        """
        if self.router_evaluator is None:
            return "unknown"

        health = self.health_config.get("health", {})
        equipment_rules = self.health_config.get("equipment_rules", {})
        router_config = equipment_rules.get("router", {})

        if not router_config.get("enabled", False):
            return "unknown"

        try:
            items = self.health_repository.get_host_items(host_id)

            result = self.router_evaluator.evaluate(
                items,
                [],
                router_config,
                int(health.get("data_timeout", 180)),
                int(health.get("problem_severity_threshold", 2)),
            )

            return result.get("status", "unknown")

        except Exception as error:
            self.logger.warning(
                "Router status lookup failed; host_id=%s error_type=%s",
                host_id,
                type(error).__name__,
            )
            return "unknown"

    def _snapshot_available(self, camera_ip):
        url = "%s://%s%s" % (
            self.protocol, camera_ip, self.snapshot_path
        )

        password_manager = HTTPPasswordMgrWithDefaultRealm()
        password_manager.add_password(
            None,
            url,
            self.credentials["username"],
            self.credentials["password"],
        )

        digest_handler = HTTPDigestAuthHandler(password_manager)
        opener = self.opener_factory(digest_handler)

        request = Request(
            url,
            headers={"User-Agent": "Fleet-Camera-Snapshot-Worker"},
        )

        try:
            with opener.open(request, timeout=self.timeout) as response:
                if getattr(response, "status", None) != 200:
                    return 0

                image_data = response.read(MAX_JPEG_BYTES + 1)

            if len(image_data) > MAX_JPEG_BYTES:
                return 0

            if (
                len(image_data) > 4
                and image_data.startswith(b"\xff\xd8")
                and image_data.endswith(b"\xff\xd9")
            ):
                return 1

            return 0

        except Exception as error:
            self.logger.warning(
                "Camera snapshot request failed; camera=%s error_type=%s",
                camera_ip,
                type(error).__name__,
            )
            return 0

    def _ensure_camera_item(self, host_id, camera_number, camera_ip):
        key = "camera_snapshot_available[%s]" % camera_ip
        name = "Camera %s: Snapshot availability (Worker)" % camera_number

        item_id, created = self.item_repository.ensure_trapper_item(
            host_id=host_id,
            name=name,
            key=key,
            value_type=3,
            description=(
                "Camera snapshot availability reported by the "
                "independent fleet camera snapshot worker."
            ),
            history=self.history,
            trends="365d",
        )

        return str(item_id), key

    def _check_and_send(self, host_name, camera_number, camera_ip, key):
        value = self._snapshot_available(camera_ip)
        self.sender.send_value(host_name, key, value)

        self.logger.info(
            "Camera snapshot processed; host=%s camera=%s value=%d",
            host_name,
            camera_number,
            value,
        )

        return {
            "host": host_name,
            "camera": camera_number,
            "ip": camera_ip,
            "value": value,
        }

    def run_once(self):
        hosts = self.host_repository.get_active_vehicle_hosts()
        hosts = list(hosts or [])

        self.logger.info(
            "Camera snapshot cycle started; active vehicles=%d",
            len(hosts),
        )

        tasks = []
        results = []
        disconnected_vehicle_ids = set()

        for host in hosts:
            vehicle_id = str(host.get("host", "")).strip()
            host_id = str(host.get("hostid", "")).strip()

            if not vehicle_id.isdigit() or not host_id:
                self.logger.warning(
                    "Skipping invalid active vehicle record."
                )
                continue

            try:
                network = VehicleNetworkConfig.from_vehicle_id(
                    vehicle_id
                )

                router_status = self._router_status(host_id)
                if router_status == "disconnected":
                    disconnected_vehicle_ids.add(vehicle_id)
                    self.logger.info(
                        "Camera snapshot skipped; vehicle=%s "
                        "reason=router_disconnected",
                        vehicle_id,
                    )

                for camera_number, camera_ip in enumerate(
                    network.cameras, start=1
                ):
                    _, key = self._ensure_camera_item(
                        host_id, camera_number, camera_ip
                    )
                    tasks.append((
                        vehicle_id,
                        camera_number,
                        camera_ip,
                        key,
                    ))

            except Exception as error:
                self.logger.exception(
                    "Camera item preparation failed for vehicle %s; "
                    "error_type=%s",
                    vehicle_id,
                    type(error).__name__,
                )
                results.append({
                    "vehicle_id": vehicle_id,
                    "error": type(error).__name__,
                })

        if disconnected_vehicle_ids:
            tasks = [
                task for task in tasks
                if task[0] not in disconnected_vehicle_ids
            ]

            for vehicle_id in sorted(disconnected_vehicle_ids):
                results.append({
                    "vehicle_id": vehicle_id,
                    "status": "skipped",
                    "reason": "router_disconnected",
                })

        completed = 0
        failed = 0

        with ThreadPoolExecutor(
            max_workers=self.max_workers,
            thread_name_prefix="camera-snapshot",
        ) as executor:
            futures = {
                executor.submit(
                    self._check_and_send,
                    host_name,
                    camera_number,
                    camera_ip,
                    key,
                ): (host_name, camera_number, camera_ip)
                for host_name, camera_number, camera_ip, key in tasks
            }

            for future in as_completed(futures):
                host_name, camera_number, camera_ip = futures[future]
                try:
                    results.append(future.result())
                    completed += 1
                except Exception as error:
                    failed += 1
                    self.logger.exception(
                        "Camera snapshot processing failed; "
                        "host=%s camera=%s ip=%s error_type=%s",
                        host_name,
                        camera_number,
                        camera_ip,
                        type(error).__name__,
                    )
                    results.append({
                        "vehicle_id": host_name,
                        "camera": camera_number,
                        "error": type(error).__name__,
                    })

        self.logger.info(
            "Camera snapshot cycle finished; vehicles=%d cameras=%d "
            "skipped_vehicles=%d failed=%d",
            len(hosts),
            completed,
            len(disconnected_vehicle_ids),
            failed,
        )

        return results
