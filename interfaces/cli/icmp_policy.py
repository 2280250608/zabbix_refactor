# -*- coding: utf-8 -*-
"""مهاجرت امن سیاست ICMP در Template روتر و خودروهای فعال."""

import argparse
import json
import logging

from application.provisioning.triggers import TriggerService
from domain.vehicles.value_objects import VehicleNetworkConfig
from infrastructure.configuration.loader import load_config
from infrastructure.logging.setup import setup_logging
from infrastructure.zabbix.client import ZabbixClient
from infrastructure.zabbix.icmp_policy import IcmpPolicy
from infrastructure.zabbix.repositories.host_repository import HostRepository
from infrastructure.zabbix.repositories.item_repository import ItemRepository
from infrastructure.zabbix.repositories.trigger_repository import TriggerRepository


ROUTER_CHECKS = ("icmpping", "icmppingloss", "icmppingsec")
ROUTER_TRIGGER_EXPRESSIONS = {
    "Mikrotik: Unavailable by ICMP ping": "availability",
    "Mikrotik: High ICMP ping loss": "loss",
    "Mikrotik: High ICMP ping response time": "response_time",
}


def one(items, label):
    if len(items) != 1:
        raise RuntimeError(
            "%s: expected exactly one match, found %d."
            % (label, len(items))
        )
    return items[0]


def plan_item_change(items, old_key, new_key, label):
    old = [item for item in items if item.get("key_") == old_key]
    new = [item for item in items if item.get("key_") == new_key]

    if len(old) > 1 or len(new) > 1 or (old and new):
        raise RuntimeError(
            "%s has duplicate or conflicting ICMP keys; manual review required."
            % label
        )
    if old:
        return {
            "itemid": str(old[0]["itemid"]),
            "old_key": old_key,
            "new_key": new_key,
            "action": "update",
        }
    if new:
        return {
            "itemid": str(new[0]["itemid"]),
            "old_key": old_key,
            "new_key": new_key,
            "action": "unchanged",
        }
    return {
        "itemid": None,
        "old_key": old_key,
        "new_key": new_key,
        "action": "missing",
    }


def main(argv=None):
    parser = argparse.ArgumentParser(
        description="Migrate fleet ICMP checks to 10 packets per 1m cycle."
    )
    parser.add_argument(
        "--apply",
        action="store_true",
        help="Apply changes. Without this option, only show the plan.",
    )
    args = parser.parse_args(argv)

    setup_logging()
    logger = logging.getLogger("fleet_monitoring.icmp_migration")

    config = load_config()
    policy = IcmpPolicy(config.get("monitoring", {}))
    if policy.packets != 10:
        raise RuntimeError("Unexpected ICMP packet policy.")

    client = ZabbixClient(config=config)
    hosts = HostRepository(client=client, config=config)
    items_repo = ItemRepository(client=client, config=config)
    trigger_repo = TriggerRepository(client=client, config=config)

    template_name = config["zabbix"]["router_template"]
    template_id = hosts.get_template_id(template_name)

    template_items = client.api_call("item.get", {
        "output": ["itemid", "name", "key_"],
        "templateids": [str(template_id)],
    })
    if not isinstance(template_items, list):
        raise RuntimeError("Invalid router template Item response.")

    template_plan = []
    for check in ROUTER_CHECKS:
        old_key = check
        new_key = policy.key(check=check)
        template_plan.append(
            plan_item_change(
                template_items, old_key, new_key,
                "Router template %s" % old_key,
            )
        )

    template_triggers = client.api_call("trigger.get", {
        "output": ["triggerid", "description", "expression"],
        "templateids": [str(template_id)],
        "expandExpression": True,
    })
    if not isinstance(template_triggers, list):
        raise RuntimeError("Invalid router template Trigger response.")

    router_trigger_plans = []
    router_keys = {
        check: policy.key(check=check)
        for check in ROUTER_CHECKS
    }

    for description, kind in ROUTER_TRIGGER_EXPRESSIONS.items():
        trigger = one(
            [
                item for item in template_triggers
                if item.get("description") == description
            ],
            "Router Trigger: %s" % description,
        )

        if kind == "availability":
            expression = "last(/%s/%s)=0" % (
                template_name, router_keys["icmpping"]
            )
        elif kind == "loss":
            key = router_keys["icmppingloss"]
            expression = (
                "min(/%s/%s,5m)>20 and min(/%s/%s,5m)<100"
                % (template_name, key, template_name, key)
            )
        else:
            expression = "avg(/%s/%s,5m)>0.15" % (
                template_name, router_keys["icmppingsec"]
            )

        old_expression = trigger.get("expression", "")
        router_trigger_plans.append({
            "triggerid": str(trigger["triggerid"]),
            "description": description,
            "old_expression": old_expression,
            "new_expression": expression,
            "changed": old_expression != expression,
        })

    active_hosts = hosts.get_active_vehicle_hosts()
    vehicle_plans = []
    trigger_service = TriggerService(
        repository=trigger_repo,
        config=config,
    )

    for host in active_hosts:
        vehicle_id = str(host["host"])
        host_id = str(host["hostid"])
        vehicle = VehicleNetworkConfig.from_vehicle_id(vehicle_id).to_dict()

        equipment_ips = [vehicle["nvr_ip"]] + list(vehicle["cameras"])
        host_items = client.api_call("item.get", {
            "output": ["itemid", "name", "key_"],
            "hostids": [host_id],
        })
        if not isinstance(host_items, list):
            raise RuntimeError(
                "Invalid Item response for vehicle %s." % vehicle_id
            )

        for ip in equipment_ips:
            old_key = "icmpping[%s]" % ip
            new_key = policy.key(ip)
            vehicle_plans.append({
                "vehicle_id": vehicle_id,
                "host_id": host_id,
                **plan_item_change(
                    host_items, old_key, new_key,
                    "Vehicle %s / %s" % (vehicle_id, ip),
                ),
            })

        expected = trigger_service.validate(vehicle)
        existing = trigger_repo.get_by_host(host_id)
        expected_names = {item["description"] for item in expected}
        names = [
            item.get("description")
            for item in existing
            if item.get("description") in expected_names
        ]
        duplicates = sorted(
            name for name in set(names) if names.count(name) > 1
        )
        if duplicates:
            raise RuntimeError(
                "Duplicate fleet Trigger descriptions on vehicle %s: %s"
                % (vehicle_id, ", ".join(duplicates))
            )

    report = {
        "mode": "apply" if args.apply else "dry-run",
        "packet_count": policy.packets,
        "interval": policy.interval,
        "template": template_name,
        "template_items": template_plan,
        "router_triggers": router_trigger_plans,
        "active_vehicle_count": len(active_hosts),
        "vehicle_equipment_items": vehicle_plans,
    }

    print(json.dumps(report, ensure_ascii=False, indent=2))

    if not args.apply:
        print(
            "Dry-run only. No Zabbix changes were made. "
            "Run with --apply to execute this plan."
        )
        return 0

    # ابتدا تمام موارد متعارض در مرحله برنامه‌ریزی بررسی شده‌اند.
    for item in template_plan:
        if item["action"] == "update":
            items_repo.update_item_key(
                item["itemid"], item["new_key"]
            )

    for trigger_plan in router_trigger_plans:
        if trigger_plan["changed"]:
            trigger_repo.update(
                trigger_plan["triggerid"],
                {"expression": trigger_plan["new_expression"]},
            )

    updated_equipment = 0
    missing_equipment = 0
    for item in vehicle_plans:
        if item["action"] == "update":
            items_repo.update_item_key(
                item["itemid"], item["new_key"]
            )
            updated_equipment += 1
        elif item["action"] == "missing":
            missing_equipment += 1

    trigger_counts = {
        "created": 0,
        "updated": 0,
        "unchanged": 0,
    }
    for host in active_hosts:
        vehicle = VehicleNetworkConfig.from_vehicle_id(
            str(host["host"])
        ).to_dict()
        result = trigger_service.configure(
            str(host["hostid"]), vehicle
        )
        for key in trigger_counts:
            trigger_counts[key] += result.get(key, 0)

    print(json.dumps({
        "status": "completed",
        "template_items_updated": sum(
            1 for item in template_plan if item["action"] == "update"
        ),
        "equipment_items_updated": updated_equipment,
        "equipment_items_missing": missing_equipment,
        "router_triggers_updated": sum(
            1 for item in router_trigger_plans if item["changed"]
        ),
        "vehicle_trigger_sync": trigger_counts,
    }, ensure_ascii=False, indent=2))

    if missing_equipment:
        logger.warning(
            "%s active vehicle equipment ICMP Items were not found; "
            "review provisioning completeness.",
            missing_equipment,
        )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
