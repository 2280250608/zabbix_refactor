import unittest

from application.reports.interval_builder import (
    build_intervals,
    build_range_intervals,
    item_status,
    duration_text,
    _next_confirmed_statuses,
)


class TestIntervalBuilder(unittest.TestCase):

    def setUp(self):
        self.item = {
            "itemid": "100",
            "_vehicle_id": "1050",
            "_vehicle_name": "Vehicle 1050",
        }

    def test_next_confirmed_statuses_skips_unknown_segments(self):
        segments = [
            {"status": "problem"},
            {"status": "unknown"},
            {"status": "unknown"},
            {"status": "healthy"},
            {"status": "unknown"},
            {"status": "problem"},
            {"status": "unknown"},
        ]

        self.assertEqual(
            _next_confirmed_statuses(segments),
            ["healthy", "healthy", "healthy", "problem", "problem", None, None],
        )

    def test_valid_baseline_and_status_transition(self):
        rows = build_intervals(
            self.item, "router", "Ping روتر",
            100, 300,
            {"100": (90, "1")},
            {"100": [(150, "0"), (200, "1")]},
        )

        self.assertEqual(
            [(r["start"], r["end"], r["status"]) for r in rows],
            [
                (100, 150, "healthy"),
                (150, 200, "problem"),
                (200, 300, "healthy"),
            ],
        )
        self.assertEqual(rows[1]["failure_state"], "recovered")
        self.assertEqual(rows[1]["duration_seconds"], 50)

    def test_initial_failure_without_baseline(self):
        rows = build_intervals(
            self.item, "router", "Ping روتر",
            100, 200,
            {},
            {"100": [(120, "0"), (150, "0")]},
        )

        self.assertEqual(
            [(r["start"], r["end"], r["status"]) for r in rows],
            [
                (100, 120, "unknown"),
                (120, 200, "problem"),
            ],
        )
        self.assertTrue(rows[1]["initial_failure"])
        self.assertEqual(rows[1]["initial_failure_time"], 120)
        self.assertTrue(rows[1]["start_estimated"])

    def test_data_gap_over_timeout_creates_unknown_segments(self):
        rows = build_intervals(
            self.item, "router", "Ping روتر",
            100, 500,
            {"100": (90, "1")},
            {"100": [(300, "0")]},
        )

        self.assertEqual(
            [(r["start"], r["end"], r["status"]) for r in rows],
            [
                (100, 271, "healthy"),
                (271, 300, "unknown"),
                (300, 481, "problem"),
                (481, 500, "unknown"),
            ],
        )
        self.assertEqual(rows[2]["failure_state"], "ongoing")

    def test_problem_is_ongoing_when_latest_sample_is_recent(self):
        rows = build_intervals(
            self.item, "router", "Ping روتر",
            100, 200,
            {"100": (90, "0")},
            {},
        )

        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]["status"], "problem")
        self.assertEqual(rows[0]["failure_state"], "ongoing")

    def test_range_builder_marks_fresh_problem_baseline_as_carried(self):
        rows = build_range_intervals(
            self.item, "router", "Ping روتر",
            100, 300,
            {"100": (90, "0")},
            {},
        )

        self.assertEqual(
            [(row["start"], row["end"], row["status"]) for row in rows],
            [
                (100, 271, "problem"),
                (271, 300, "unknown"),
            ],
        )
        self.assertTrue(rows[0]["carried_from_before"])
        self.assertFalse(rows[0]["initial_failure"])
        self.assertEqual(rows[0]["failure_state"], "ongoing")
        self.assertFalse(rows[1]["carried_from_before"])

    def test_range_builder_rejects_stale_baseline(self):
        rows = build_range_intervals(
            self.item, "router", "Ping روتر",
            300, 500,
            {"100": (100, "0")},
            {},
        )

        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]["status"], "unknown")
        self.assertFalse(rows[0]["carried_from_before"])

    def test_range_builder_confirms_ping_transition_with_three_samples(self):
        rows = build_range_intervals(
            self.item, "router", "Ping روتر",
            100, 300,
            {"100": (90, "1")},
            {"100": [
                (110, "0"), (120, "0"), (130, "0"),
                (140, "1"), (150, "1"), (160, "1"),
            ]},
            confirm_samples=3,
        )

        self.assertEqual(
            [(row["start"], row["end"], row["status"]) for row in rows],
            [
                (100, 110, "healthy"),
                (110, 140, "problem"),
                (140, 300, "healthy"),
            ],
        )
        self.assertEqual(rows[1]["failure_state"], "recovered")

    def test_overall_status_mapping(self):
        self.assertEqual(item_status("0", "overall"), "healthy")
        self.assertEqual(item_status("1", "overall"), "problem")
        self.assertEqual(item_status("2", "overall"), "unknown")
        self.assertEqual(item_status("invalid", "overall"), "unknown")

    def test_duration_text(self):
        self.assertEqual(duration_text(0), "0 دقیقه")
        self.assertEqual(duration_text(90061), "1 روز و 1 ساعت و 1 دقیقه")


if __name__ == "__main__":
    unittest.main()
