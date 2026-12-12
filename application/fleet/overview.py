"""تجمیع وضعیت خودروها برای نمای کلی ناوگان."""


STATUSES = ("healthy", "problem", "unknown", "disconnected", "unstable")


def build_fleet_overview(vehicles, generated_at):
    """ساخت شمارنده‌های ناوگان بدون تغییر داده‌های ورودی."""
    distribution = {
        status: sum(
            1 for vehicle in vehicles
            if (vehicle.get("health") or {}).get("status") == status
        )
        for status in STATUSES
    }

    def has_router_snmp(vehicle):
        equipment = vehicle.get("equipment") or {}
        router = equipment.get("router") or {}
        checks = router.get("checks") or {}
        snmp = checks.get("snmp") or {}
        return snmp.get("status") == "healthy"

    healthy_with_data = sum(
        1 for vehicle in vehicles
        if (vehicle.get("health") or {}).get("status") == "healthy"
        and has_router_snmp(vehicle)
    )
    healthy = distribution["healthy"]

    problem_with_data = sum(
        1 for vehicle in vehicles
        if (vehicle.get("health") or {}).get("status") == "problem"
        and has_router_snmp(vehicle)
    )
    problem = distribution["problem"]

    counts = {
        "total": len(vehicles),
        "healthy": healthy,
        "healthy_with_data": healthy_with_data,
        "healthy_without_data": healthy - healthy_with_data,
        "problem": problem,
        "problem_with_data": problem_with_data,
        "problem_without_data": problem - problem_with_data,
        "unknown": distribution["unknown"],
        "disconnected": distribution["disconnected"],
        "unstable": distribution["unstable"],
        "status_distribution": distribution,
    }

    return {
        "generated_at": int(generated_at),
        "counts": counts,
        "vehicles": vehicles,
    }
