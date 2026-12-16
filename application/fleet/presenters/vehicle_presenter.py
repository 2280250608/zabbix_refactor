"""Public API representation of a vehicle and its equipment."""

from copy import deepcopy


SCHEMA_VERSION = 1

STATUS_MAP = {
    "healthy": "healthy",
    "problem": "problem",
    "unknown": "unknown",
    "disconnected": "disconnected",
    "available": "healthy",
    "unavailable": "problem",
    "unstable": "unstable",
}


def normalize_status(value):
    """Map evaluator statuses to the public API status vocabulary."""
    return STATUS_MAP.get(value, "unknown")


def _check(status, value=None):
    result = {"status": normalize_status(status)}
    if value is not None:
        result["value"] = value
    return result


def _diagnostics(source):
    return {
        key: deepcopy(source[key])
        for key in ("problems", "unknowns", "active_triggers", "reason")
        if key in source
    }


def _numeric_metric(value, unit):
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return None
    return {"value": value, "unit": unit}


def _present_router(source):
    items = source.get("items") or {}

    metrics = {}
    loss = _numeric_metric(
        items.get("Mikrotik: ICMP loss"), "%"
    )
    response_time = _numeric_metric(
        items.get("Mikrotik: ICMP response time"), "ms"
    )

    if loss is not None:
        metrics["icmp_loss"] = loss
    if response_time is not None:
        metrics["response_time"] = response_time

    result = {
        "status": normalize_status(source.get("status")),
        "checks": {
            "snmp": _check(source.get("snmp_status")),
            "ping": _check(source.get("ping_status")),
        },
        "metrics": metrics,
    }

    severe = source.get("severe_network_instability")
    if isinstance(severe, dict):
        result["severe_network_instability"] = {
            "severe": bool(severe.get("severe", False)),
            "transitions": int(severe.get("transitions", 0) or 0),
            "sample_count": int(severe.get("sample_count", 0) or 0),
            "window_size": int(severe.get("window_size", 5) or 5),
            "start_clock": severe.get("start_clock"),
            "end_clock": severe.get("end_clock"),
        }
    result.update(_diagnostics(source))
    return result


def _present_wifi(source):
    interface_status = source.get("interface_status")

    if source.get("status") == "disabled":
        check_status = "unknown"
    elif interface_status is None:
        check_status = "unknown"
    else:
        check_status = (
            "healthy" if interface_status == 1 else "problem"
        )

    check = _check(check_status, interface_status)

    result = {
        "status": normalize_status(source.get("status")),
        "affects_health": bool(source.get("affects_health", False)),
        "checks": {"operational_status": check},
    }
    result.update(_diagnostics(source))
    return result


def _present_nvr(source):
    items = source.get("items") or {}

    result = {
        "status": normalize_status(source.get("status")),
        "checks": {
            "ping": _check(items.get("NVR: ICMP ping")),
            "http": _check(items.get("NVR: HTTP service status")),
            "rtsp": _check(items.get("NVR: RTSP service status")),
        },
    }
    result.update(_diagnostics(source))
    return result


def _present_cameras(source):
    cameras = []

    for camera in source.get("cameras") or []:
        cameras.append({
            "id": camera.get("camera"),
            "status": normalize_status(camera.get("status")),
            "checks": {
                "ping": _check(camera.get("ping")),
                "snapshot": _check(camera.get("snapshot")),
            },
        })

    result = {
        "status": normalize_status(source.get("status")),
        "summary": {
            "healthy": int(source.get("healthy", 0) or 0),
            "failed": int(source.get("failed", 0) or 0),
            "unknown": int(source.get("unknown", 0) or 0),
            "minimum_healthy": int(source.get("minimum_healthy", 0) or 0),
        },
        "items": cameras,
    }
    result.update(_diagnostics(source))
    return result


def present_equipment(equipment):
    """Build the stable public equipment contract."""
    equipment = equipment or {}
    result = {}

    presenters = {
        "router": _present_router,
        "wifi": _present_wifi,
        "nvr": _present_nvr,
        "cameras": _present_cameras,
    }

    for name, source in equipment.items():
        presenter = presenters.get(name)

        if presenter is not None:
            result[name] = presenter(source or {})
        else:
            # Preserve future equipment types without inventing checks.
            source = source or {}
            result[name] = {
                "status": normalize_status(source.get("status")),
                **_diagnostics(source),
            }

    return result


def present_vehicle_health(health):
    """Separate health summary from equipment in the public API."""
    health = deepcopy(health or {})

    equipment = present_equipment(health.pop("equipment", {}))
    health.pop("notifications", None)

    return {
        "schema_version": SCHEMA_VERSION,
        "health": health,
        "equipment": equipment,
    }
