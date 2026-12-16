"""
مسئولیت: ارزیابی سلامت دوربین‌ها.
وظایف: بررسی Ping و Snapshot، شمارش دوربین سالم، خراب و نامشخص.
وابستگی‌ها: توابع مشترک ارزیاب.
محدودیت: تعداد دوربین و حداقل تعداد سالم از تنظیمات خوانده می‌شود.
"""

from application.health.evaluators.base import (
    find_item, is_data_fresh, value_is_one, add_problem,
    equipment_problems,
)


class CameraEvaluator:
    def evaluate(self, items, config, default_timeout, severity, now=None):
        timeout = int(config.get("data_timeout", default_timeout))
        minimum = int(config.get("minimum_healthy", 3))
        count = int(config.get("count", 3))

        healthy = failed = unknown = 0
        cameras = []
        unknowns = []
        problems = []

        for number in range(1, count + 1):
            ping_name = "Camera %d: ICMP ping" % number
            worker_snapshot_name = (
                "Camera %d: Snapshot availability (Worker)" % number
            )
            ping = find_item(items, ping_name)
            snapshot = find_item(items, worker_snapshot_name)


            ping_fresh = is_data_fresh(ping, timeout, now)
            snapshot_fresh = is_data_fresh(snapshot, timeout, now)
            ping_failed = ping_fresh and not value_is_one(ping)
            snapshot_failed = snapshot_fresh and not value_is_one(snapshot)

            if ping_failed:
                add_problem(
                    problems, "cameras",
                    "Camera %d ICMP ping unavailable" % number, severity
                )
            if snapshot_failed:
                add_problem(
                    problems, "cameras",
                    "Camera %d snapshot unavailable" % number, severity
                )

            if not ping_fresh:
                unknowns.append(
                    ping_name + ": missing or outdated monitoring data"
                )
            if not snapshot_fresh:
                unknowns.append(
                    worker_snapshot_name + ": missing or outdated monitoring data"
                )

            if ping_failed or snapshot_failed:
                status = "problem"
                failed += 1
            elif not ping_fresh or not snapshot_fresh:
                status = "unknown"
                unknown += 1
            else:
                status = "healthy"
                healthy += 1

            cameras.append({
                "camera": number,
                "status": status,
                "ping": (
                    "available" if ping_fresh and value_is_one(ping)
                    else "unavailable" if ping_failed else "unknown"
                ),
                "snapshot": (
                    "available"
                    if snapshot_fresh and value_is_one(snapshot)
                    else "unavailable" if snapshot_failed else "unknown"
                ),
            })

        if healthy >= minimum:
            group_status = "healthy"
        elif healthy + unknown < minimum:
            group_status = "problem"
        else:
            group_status = "unknown"

        return {
            "status": group_status,
            "healthy": healthy,
            "failed": failed,
            "unknown": unknown,
            "minimum_healthy": minimum,
            "cameras": cameras,
            "problems": equipment_problems(problems, "cameras"),
            "unknowns": unknowns,
        }, problems
