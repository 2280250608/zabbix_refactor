# -*- coding: utf-8 -*-
"""مسیر خواندنی نمای کلی ناوگان."""

FLEET_PATH = "/api/fleet"


def get_fleet_payload(fleet_service):
    """دریافت و اعتبارسنجی پاسخ سرویس ناوگان."""
    if fleet_service is None:
        raise LookupError("Fleet service is not configured.")

    result = fleet_service.get_fleet()
    if not isinstance(result, dict):
        raise TypeError("Fleet service returned an invalid response.")
    return result


VEHICLE_PATH = "/api/vehicle"


def get_vehicle_payload(fleet_service, vehicle_id):
    """دریافت جزئیات یک خودرو؛ در صورت نبودن، None برمی‌گرداند."""
    if fleet_service is None:
        raise LookupError("Fleet service is not configured.")

    result = fleet_service.get_vehicle(vehicle_id)
    if result is not None and not isinstance(result, dict):
        raise TypeError("Vehicle service returned an invalid response.")
    return result
