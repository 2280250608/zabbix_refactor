"""تست‌های واحد پردازش وابستگی روتر در گزارش تجهیزات."""

import unittest

from application.reports.transition_builder import (
    apply_router_dependency,
    transition_status_label,
    transition_equipment_label,
    equipment_filter_matches,
    equipment_issue_text,
    build_transition_rows,
    build_item_totals,
)


class TestRouterDependency(unittest.TestCase):

    def setUp(self):
        self.router = {
            "itemid": "1",
            "_vehicle_id": "1050",
            "_equipment": "router",
            "_check_label": "Ping روتر",
        }
        self.nvr = {
            "itemid": "2",
            "_vehicle_id": "1050",
            "_equipment": "nvr",
            "_check_label": "Ping دستگاه NVR",
        }

    @staticmethod
    def interval(start, end, status="healthy", **extra):
        result = {
            "start": start,
            "end": end,
            "status": status,
            "status_label": "سالم",
            "estimated": False,
            "start_estimated": False,
            "failure_state": "",
            "failure_state_label": "-",
        }
        result.update(extra)
        return result

    def test_router_outage_masks_only_overlapping_part(self):
        intervals = {
            "1": [self.interval(100, 200, "problem")],
            "2": [self.interval(50, 250)],
        }

        apply_router_dependency(
            [self.router, self.nvr], intervals
        )

        result = intervals["2"]
        self.assertEqual(
            [(x["start"], x["end"], x["status"]) for x in result],
            [
                (50, 100, "healthy"),
                (100, 200, "unknown"),
                (200, 250, "healthy"),
            ],
        )
        self.assertTrue(result[1]["router_dependency"])
        self.assertTrue(result[1]["estimated"])
        self.assertEqual(result[1]["duration_seconds"], 100)

    def test_unstable_router_does_not_mask_downstream_equipment(self):
        intervals = {
            "1": [self.interval(100, 200, "unstable")],
            "2": [self.interval(50, 250)],
        }

        apply_router_dependency(
            [self.router, self.nvr], intervals
        )

        self.assertEqual(
            [
                (x["start"], x["end"], x["status"])
                for x in intervals["2"]
            ],
            [(50, 250, "healthy")],
        )
        self.assertFalse(
            intervals["2"][0].get("router_dependency", False)
        )

    def test_adjacent_router_outages_are_merged(self):
        second_router = dict(self.router, itemid="3")
        intervals = {
            "1": [self.interval(100, 150, "problem")],
            "3": [self.interval(150, 200, "problem")],
            "2": [self.interval(50, 250)],
        }

        apply_router_dependency(
            [self.router, second_router, self.nvr], intervals
        )

        self.assertEqual(
            [
                (x["start"], x["end"], x["status"])
                for x in intervals["2"]
            ],
            [
                (50, 100, "healthy"),
                (100, 200, "unknown"),
                (200, 250, "healthy"),
            ],
        )

    def test_other_vehicle_and_router_are_not_modified(self):
        other_vehicle_nvr = dict(
            self.nvr, itemid="4", _vehicle_id="1051"
        )
        intervals = {
            "1": [self.interval(100, 200, "problem")],
            "2": [self.interval(50, 250)],
            "4": [self.interval(50, 250)],
        }

        apply_router_dependency(
            [self.router, self.nvr, other_vehicle_nvr], intervals
        )

        self.assertEqual(
            intervals["1"][0]["status"], "problem"
        )
        self.assertEqual(
            intervals["4"][0]["status"], "healthy"
        )

    def test_initial_failure_inside_router_outage_is_removed(self):
        initial = self.interval(
            100, 250, "problem",
            initial_failure=True,
            initial_failure_time=120,
        )
        intervals = {
            "1": [self.interval(100, 200, "problem")],
            "2": [initial],
        }

        apply_router_dependency(
            [self.router, self.nvr], intervals
        )

        self.assertTrue(
            all(
                "initial_failure" not in part
                and "initial_failure_time" not in part
                for part in intervals["2"]
            )
        )


class TestTransitionHelpers(unittest.TestCase):

    def test_status_labels(self):
        self.assertEqual(transition_status_label("healthy"), "سالم")
        self.assertEqual(transition_status_label("problem"), "دارای مشکل")
        self.assertEqual(transition_status_label("unknown"), "نامشخص")
        self.assertEqual(transition_status_label("invalid"), "نامشخص")

    def test_camera_equipment_label(self):
        self.assertEqual(
            transition_equipment_label({
                "equipment": "camera",
                "check": "دوربین ۲ - دریافت تصویر",
            }),
            "دوربین ۲",
        )

    def test_equipment_filter_matches_exact_camera(self):
        item = {
            "_equipment": "camera",
            "_check_label": "دوربین ۲ - دریافت تصویر",
        }
        self.assertTrue(equipment_filter_matches(item, "camera"))
        self.assertTrue(equipment_filter_matches(item, "camera:۲"))
        self.assertFalse(equipment_filter_matches(item, "camera:3"))
        self.assertFalse(equipment_filter_matches(item, "router"))
        self.assertTrue(equipment_filter_matches(item, ""))

    def test_unknown_equipment_filter_does_not_match(self):
        item = {
            "_equipment": "nvr",
            "_check_label": "Ping دستگاه NVR",
        }
        self.assertFalse(equipment_filter_matches(item, "invalid"))


class TestEquipmentIssueText(unittest.TestCase):

    def test_healthy_and_unknown_descriptions(self):
        self.assertEqual(
            equipment_issue_text({
                "status": "healthy",
                "check": "Ping روتر",
                "equipment_label": "روتر",
            }),
            "Ping روتر به‌درستی کار می‌کرده است.",
        )
        self.assertEqual(
            equipment_issue_text({
                "status": "unknown",
                "check": "سرویس HTTP",
            }),
            "وضعیت سرویس HTTP مشخص نیست؛ داده کافی برای بررسی دریافت نشده است.",
        )

    def test_known_equipment_failure_descriptions(self):
        self.assertEqual(
            equipment_issue_text({
                "status": "problem",
                "check": "Ping روتر",
            }),
            "روتر به درخواست‌های شبکه پاسخ نداده است.",
        )
        self.assertEqual(
            equipment_issue_text({
                "status": "problem",
                "check": "سرویس RTSP",
            }),
            "سرویس انتقال تصویر NVR در دسترس نبوده است.",
        )

    def test_camera_failure_descriptions(self):
        self.assertEqual(
            equipment_issue_text({
                "status": "problem",
                "check": "دوربین ۲ - Ping",
            }),
            "دوربین ۲ به درخواست Ping پاسخ نداده است.",
        )
        self.assertEqual(
            equipment_issue_text({
                "status": "problem",
                "check": "دوربین ۳ - دریافت تصویر",
            }),
            "دریافت تصویر از دوربین ۳ موفق نبوده است.",
        )

    def test_wifi_and_fallback_descriptions(self):
        self.assertEqual(
            equipment_issue_text({
                "status": "problem",
                "check": "Wi-Fi وضعیت عملیاتی",
            }),
            "وضعیت عملیاتی رابط Wi-Fi مشکل داشته است.",
        )
        self.assertEqual(
            equipment_issue_text({
                "status": "problem",
                "check": "بررسی اختصاصی",
            }),
            "در بررسی بررسی اختصاصی نتیجه ناموفق ثبت شده است.",
        )


class TestBuildTransitionRows(unittest.TestCase):

    def setUp(self):
        self.item = {
            "itemid": "10",
            "_vehicle_id": "1050",
            "_vehicle_name": "Vehicle 1050",
            "_equipment": "router",
            "_check_label": "Ping روتر",
        }

    @staticmethod
    def part(start, end, status, estimated=False, **extra):
        result = {
            "start": start,
            "end": end,
            "status": status,
            "estimated": estimated,
            "check": "Ping روتر",
            "equipment": "router",
            "equipment_label": "روتر",
        }
        result.update(extra)
        return result

    def build(self, intervals, start=100, end=400):
        return build_transition_rows(
            [],
            [self.item],
            {"10": intervals},
            None,
            start,
            end,
        )

    def test_healthy_to_problem_transition(self):
        rows = self.build([
            self.part(100, 200, "healthy"),
            self.part(200, 400, "problem"),
        ])

        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]["change_time"], 200)
        self.assertEqual(rows[0]["previous_status"], "healthy")
        self.assertEqual(rows[0]["new_status"], "problem")
        self.assertEqual(rows[0]["duration_seconds"], 100)
        self.assertEqual(rows[0]["duration_kind"], "مدت سلامت")
        self.assertEqual(rows[0]["duration_text"], "1 دقیقه")

    def test_unknown_between_confirmed_states_is_ignored(self):
        rows = self.build([
            self.part(100, 180, "healthy"),
            self.part(180, 250, "unknown", True),
            self.part(250, 400, "problem"),
        ])

        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]["change_time"], 250)
        self.assertEqual(rows[0]["duration_seconds"], 80)
        self.assertEqual(rows[0]["duration_kind"], "مدت سلامت")

    def test_problem_unknown_healthy_closes_same_failure(self):
        rows = self.build([
            self.part(100, 180, "problem"),
            self.part(180, 250, "unknown", True),
            self.part(250, 400, "healthy"),
        ])

        self.assertEqual(len(rows), 2)

        recovery = next(
            row for row in rows
            if (
                row["previous_status"] == "problem"
                and row["new_status"] == "healthy"
            )
        )
        self.assertEqual(recovery["change_time"], 250)
        self.assertEqual(recovery["duration_seconds"], 150)
        self.assertEqual(recovery["duration_kind"], "مدت خرابی")

    def test_initial_failure_is_reported(self):
        rows = self.build([
            self.part(
                150, 400, "problem",
                initial_failure=True,
                initial_failure_time=150,
            ),
        ])

        self.assertEqual(len(rows), 2)

        events_by_kind = {
            row["duration_kind"]: row for row in rows
        }

        self.assertEqual(
            events_by_kind["مدت خرابی"]["duration_seconds"], 250
        )
        self.assertEqual(
            events_by_kind["مدت نامشخص"]["duration_seconds"], 50
        )

        for row in rows:
            self.assertEqual(row["change_time"], 150)
            self.assertEqual(row["previous_status"], "unknown")
            self.assertEqual(row["new_status"], "problem")

    def test_estimated_problem_start_has_unknown_duration(self):
        rows = self.build([
            self.part(100, 200, "healthy"),
            self.part(200, 400, "problem", estimated=True),
        ])

        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]["duration_kind"], "(شروع تخمینی)")
        self.assertEqual(rows[0]["duration_text"], "نامشخص")
        self.assertFalse(rows[0]["duration_estimated"])

    def test_equipment_filter_is_applied(self):
        rows = build_transition_rows(
            [],
            [self.item],
            {"10": [
                self.part(100, 200, "healthy"),
                self.part(200, 400, "problem"),
            ]},
            "nvr",
            100,
            400,
        )
        self.assertEqual(rows, [])


class TestBuildItemTotals(unittest.TestCase):

    def setUp(self):
        self.items = [
            {
                "itemid": "10",
                "_vehicle_id": "1050",
                "_vehicle_name": "Vehicle 1050",
                "_equipment": "router",
                "_check_label": "Ping روتر",
            }
        ]

    def test_durations_are_clipped_to_report_range(self):
        intervals = {
            "10": [
                {"start": 50, "end": 150, "status": "healthy"},
                {"start": 150, "end": 250, "status": "problem"},
                {"start": 250, "end": 350, "status": "unknown"},
            ]
        }

        rows = build_item_totals(
            self.items, intervals, None, 100, 300
        )

        self.assertEqual(len(rows), 1)
        row = rows[0]
        self.assertEqual(row["healthy_seconds"], 50)
        self.assertEqual(row["problem_seconds"], 100)
        self.assertEqual(row["unknown_seconds"], 50)

    def test_current_status_uses_last_interval(self):
        intervals = {
            "10": [
                {"start": 100, "end": 200, "status": "healthy"},
                {"start": 200, "end": 350, "status": "problem"},
            ]
        }

        rows = build_item_totals(
            self.items, intervals, None, 100, 300
        )

        self.assertEqual(rows[0]["current_status"], "problem")
        self.assertEqual(rows[0]["current_duration_seconds"], 150)
        self.assertEqual(rows[0]["problem_text"], "1 دقیقه")

    def test_empty_intervals_return_unknown_and_zero_totals(self):
        rows = build_item_totals(
            self.items, {}, None, 100, 300
        )

        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]["current_status"], "unknown")
        self.assertEqual(rows[0]["current_duration_seconds"], 0)
        self.assertEqual(rows[0]["healthy_seconds"], 0)
        self.assertEqual(rows[0]["problem_seconds"], 0)
        self.assertEqual(rows[0]["unknown_seconds"], 0)

    def test_equipment_filter_excludes_unmatched_item(self):
        rows = build_item_totals(
            self.items,
            {"10": []},
            "nvr",
            100,
            300,
        )
        self.assertEqual(rows, [])

    def test_results_are_sorted_by_vehicle_and_item(self):
        items = [
            dict(self.items[0], itemid="12", _vehicle_id="1051",
                 _check_label="Ping روتر"),
            dict(self.items[0], itemid="11", _check_label="SNMP"),
        ]

        rows = build_item_totals(
            items, {}, None, 100, 300
        )

        self.assertEqual(
            [(row["vehicle_id"], row["item_id"]) for row in rows],
            [("1050", "11"), ("1051", "12")],
        )


if __name__ == "__main__":
    unittest.main()
