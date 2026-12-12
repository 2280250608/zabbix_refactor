"""
مسئولیت: ایجاد و اطمینان از وجود Itemهای NVR و دوربین‌ها.
وظایف: ساخت Interface موردنیاز NVR، استفاده از Agent اصلی Host برای دوربین،
و تعریف Itemهای ICMP، HTTP، RTSP و Snapshot.
وابستگی‌ها: HostRepository، ItemRepository و تنظیمات Monitoring.
محدودیت: Item موجود فقط بر اساس key_ استفاده می‌شود و Drift آن اصلاح نمی‌شود.
"""

from infrastructure.zabbix.repositories.host_repository import HostRepository
from infrastructure.zabbix.repositories.item_repository import ItemRepository
from infrastructure.zabbix.icmp_policy import IcmpPolicy


class EquipmentService:
    def __init__(
        self,
        host_repository=None,
        item_repository=None,
        config=None,
    ):
        self.host_repository = host_repository or HostRepository()
        self.item_repository = item_repository or ItemRepository()
        self.config = config or {}

    def _monitoring_config(self):
        monitoring = self.config.get("monitoring", {})
        required = ("history", "icmp_interval", "service_interval", "icmp_packets")
        missing = [key for key in required if key not in monitoring]
        if missing:
            raise ValueError(
                "Monitoring configuration is missing: %s"
                % ", ".join(missing)
            )
        return monitoring

    def _camera_config(self):
        camera = self.config.get("camera", {})
        required = ("snapshot_interval", "history")
        missing = [key for key in required if key not in camera]
        if missing:
            raise ValueError(
                "Camera configuration is missing: %s" % ", ".join(missing)
            )
        return camera

    @staticmethod
    def _require_nonempty_string(section, key, label):
        value = section.get(key) if isinstance(section, dict) else None
        if not isinstance(value, str) or not value.strip():
            raise ValueError(
                "Missing or invalid provisioning setting: %s.%s"
                % (label, key)
            )
        return value.strip()

    def validate_configuration(self):
        """اعتبارسنجی تنظیمات تجهیزات، بدون ایجاد Interface یا Item."""
        monitoring = self.config.get("monitoring")
        camera = self.config.get("camera")

        if not isinstance(monitoring, dict):
            raise ValueError("Missing or invalid monitoring configuration.")
        if not isinstance(camera, dict):
            raise ValueError("Missing or invalid camera configuration.")

        for key in ("history", "icmp_interval", "service_interval"):
            self._require_nonempty_string(monitoring, key, "monitoring")

        IcmpPolicy(monitoring)

        for key in ("snapshot_interval", "history"):
            self._require_nonempty_string(camera, key, "camera")

        return True

    def configure_nvr(self, host_id, nvr_ip, tracker=None):
        monitoring = self._monitoring_config()
        icmp = IcmpPolicy(monitoring)
        interface_id = self.host_repository.get_or_create_agent_interface(
            host_id, nvr_ip, tracker=tracker
        )

        definitions = (
            (
                "NVR: ICMP ping",
                icmp.key(nvr_ip),
                monitoring["icmp_interval"],
            ),
            (
                "NVR: HTTP service status",
                "net.tcp.service[http,%s,80]" % nvr_ip,
                monitoring["service_interval"],
            ),
            (
                "NVR: RTSP service status",
                "net.tcp.service[tcp,%s,554]" % nvr_ip,
                monitoring["service_interval"],
            ),
        )

        result = {}
        for name, key, interval in definitions:
            ensure = (
                self.item_repository.ensure_icmp_item
                if name == "NVR: ICMP ping"
                else self.item_repository.ensure_item
            )
            item_args = {
                "host_id": host_id,
                "interface_id": interface_id,
                "name": name,
                "key": key,
                "item_type": 3,
                "interval": interval,
                "history": monitoring["history"],
                "value_type": 3,
                "status": 0,
                "tracker": tracker,
            }
            if name == "NVR: ICMP ping":
                item_args["legacy_key"] = "icmpping[%s]" % nvr_ip
            result[name] = ensure(**item_args)


        return result

    def configure_camera(self, host_id, camera_id, camera_ip, tracker=None):
        monitoring = self._monitoring_config()
        icmp = IcmpPolicy(monitoring)
        camera = self._camera_config()
        interface_id = self.host_repository.get_agent_interface(host_id)

        ping_id = self.item_repository.ensure_icmp_item(
            host_id=host_id,
            interface_id=interface_id,
            name="Camera %s: ICMP ping" % camera_id,
            key=icmp.key(camera_ip),
            legacy_key="icmpping[%s]" % camera_ip,
            item_type=3,
            interval=monitoring["icmp_interval"],
            history=monitoring["history"],
            value_type=3,
            status=0,
            tracker=tracker,
        )

        snapshot_id, _ = self.item_repository.ensure_trapper_item(
            host_id=host_id,
            name="Camera %s: Snapshot availability (Worker)" % camera_id,
            key="camera_snapshot_available[%s]" % camera_ip,
            value_type=3,
            description=(
                "Camera snapshot availability reported by "
                "the independent Fleet Camera Snapshot Worker."
            ),
            history=camera["history"],
            tracker=tracker,
        )

        return {"ping": ping_id, "snapshot": snapshot_id}

    def configure(self, host_id, vehicle, tracker=None):
        result = {
            "nvr": self.configure_nvr(host_id, vehicle["nvr_ip"], tracker=tracker),
            "cameras": {},
        }

        for camera_number, camera_ip in enumerate(
            vehicle["cameras"], start=1
        ):
            result["cameras"][str(camera_number)] = self.configure_camera(
                host_id, camera_number, camera_ip, tracker=tracker
            )

        return result
