# -*- coding: utf-8 -*-
"""
مسئولیت: ساخت و تجمیع وابستگی‌های مشترک لایه Application.

وظایف:
- ساخت یک ZabbixClient مشترک برای Repositoryهای Zabbix
- ساخت سرویس تأیید هشدارهای Reboot و Overnight
- اتصال Repositoryهای Host، Trigger و Event
- اتصال Outbox پایدار، Audit و Trapper Sender

وابستگی‌ها:
- تنظیمات مرکزی پروژه
- Repositoryهای زیرساخت Zabbix و Persistence
- AlertAcknowledgementService

محدودیت‌ها:
- ساخت سرویس به‌تنهایی هیچ درخواست شبکه‌ای اجرا نمی‌کند.
- هیچ Eventای را تأیید نمی‌کند.
- هیچ مقداری به Trapper ارسال نمی‌کند.
- مدیریت چرخه عمر HTTP و Worker خارج از مسئولیت این فایل است.
"""

from pathlib import Path

from application.alerts.history_service import AlertsHistoryService
from application.alerts.acknowledgement_service import (
    AlertAcknowledgementService,
)
from application.reports.service import ReportService
from application.fleet.service import FleetService
from application.vehicles.management_service import VehicleManagementService
from application.health.service import HealthService
from application.notifications.problem_service import VehicleProblemService
from application.notifications.vehicle_service import VehicleNotificationService
from application.notifications.service import NotificationService
from infrastructure.configuration.loader import load_config
from infrastructure.persistence.acknowledgement_audit import (
    AcknowledgementAudit,
)
from infrastructure.persistence.acknowledgement_outbox_repository import (
    AcknowledgementOutboxRepository,
)
from infrastructure.persistence.audit_repository import AuditRepository
from infrastructure.notifications.audit import NotificationAudit
from infrastructure.notifications.providers.bale import BaleProvider
from infrastructure.zabbix.client import ZabbixClient
from infrastructure.zabbix.repositories.event_repository import (
    EventRepository,
)
from infrastructure.zabbix.repositories.host_repository import (
    HostRepository,
)
from infrastructure.zabbix.repositories.health_repository import (
    HealthRepository,
)
from infrastructure.zabbix.repositories.report_repository import (
    ReportRepository,
)
from infrastructure.zabbix.repositories.trigger_repository import (
    TriggerRepository,
)
from infrastructure.zabbix.trapper_sender import ZabbixTrapperSender


PROJECT_ROOT = Path(__file__).resolve().parents[2]


def build_acknowledgement_service(config=None, client=None):
    """
    سرویس ACK را با وابستگی‌های مشترک پروژه می‌سازد.

    پارامتر config برای تزریق تنظیمات در آزمون‌ها قابل استفاده است.
    """
    if config is None:
        config = load_config()

    if client is None:
        client = ZabbixClient(config=config)

    host_repository = HostRepository(client=client)
    trigger_repository = TriggerRepository(client=client)
    event_repository = EventRepository(client=client)

    outbox = AcknowledgementOutboxRepository(
        path=str(PROJECT_ROOT / "run" / "acknowledgement_outbox.json")
    )

    audit_repository = AuditRepository(
        str(PROJECT_ROOT / "run" / "acknowledgement_audit.jsonl")
    )
    acknowledgement_audit = AcknowledgementAudit(audit_repository)

    sender = ZabbixTrapperSender()

    return AlertAcknowledgementService(
        host_repository=host_repository,
        trigger_repository=trigger_repository,
        event_repository=event_repository,
        sender=sender,
        audit=acknowledgement_audit,
        outbox=outbox,
    )



def build_report_service(config=None, client=None):
    """سرویس گزارش را با Client و Repositoryهای مشترک می‌سازد."""
    if config is None:
        config = load_config()

    if client is None:
        client = ZabbixClient(config=config)

    host_repository = HostRepository(client=client)
    report_repository = ReportRepository(client=client)

    return ReportService(
        host_repository=host_repository,
        report_repository=report_repository,
    )


def build_fleet_service(config=None, client=None):
    """سرویس فقط‌خواندنی ناوگان را با Client مشترک می‌سازد."""
    if config is None:
        config = load_config()

    if client is None:
        client = ZabbixClient(config=config)

    host_repository = HostRepository(client=client, config=config)
    health_repository = HealthRepository(client=client)
    health_service = HealthService(repository=health_repository)

    return FleetService(
        host_repository=host_repository,
        health_service=health_service,
    )


def build_http_services(config=None):
    """سرویس‌های HTTP را با یک ZabbixClient مشترک می‌سازد."""
    if config is None:
        config = load_config()

    client = ZabbixClient(config=config)

    acknowledgement_service = build_acknowledgement_service(
        config=config,
        client=client,
    )
    report_service = build_report_service(
        config=config,
        client=client,
    )
    fleet_service = build_fleet_service(
        config=config,
        client=client,
    )

    alerts_history_service = AlertsHistoryService(
        host_repository=HostRepository(client=client, config=config),
        trigger_repository=TriggerRepository(client=client),
        event_repository=EventRepository(client=client),
        audit_repository=AuditRepository(
            str(PROJECT_ROOT / "run" / "acknowledgement_audit.jsonl")
        ),
    )

    # سرویس اعلان فقط در صورت فعال‌بودن صریح Bale ساخته می‌شود.
    notification_service = None
    bale_config = (
        config.get("notifications", {}).get("bale", {})
        if isinstance(config.get("notifications", {}), dict)
        else {}
    )

    if bale_config.get("enabled", False):
        notification_audit = NotificationAudit(
            AuditRepository(
                str(PROJECT_ROOT / "run" / "notification_audit.jsonl")
            )
        )
        bale_provider = BaleProvider(
            token=bale_config["token"],
            chat_id=bale_config["chat_id"],
            timeout=bale_config.get("timeout", 15),
        )
        notification_application_service = NotificationService(
            provider=bale_provider,
            audit=notification_audit,
        )
        notification_service = VehicleNotificationService(
            problem_service=VehicleProblemService(
                host_repository=HostRepository(client=client, config=config),
                trigger_repository=TriggerRepository(client=client),
                event_repository=EventRepository(client=client),
            ),
            notification_service=notification_application_service,
            fleet_service=fleet_service,
        )

    vehicle_management_service = VehicleManagementService.build(
        config=config,
        client=client,
        fleet_service=fleet_service,
    )

    return (
        acknowledgement_service,
        report_service,
        fleet_service,
        alerts_history_service,
        notification_service,
        vehicle_management_service,
    )
