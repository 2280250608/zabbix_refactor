import unittest

from application.reports.interval_builder import (
    build_first_record_intervals,
)


class TestFirstRecordIntervals(unittest.TestCase):

    def setUp(self):
        self.item = {
            "itemid": "100",
            "_vehicle_id": "1050",
            "_vehicle_name": "Vehicle 1050",
        }

    def test_does_not_create_segments_before_first_record(self):
        rows = build_first_record_intervals(
            self.item, "router", "Ping روتر",
            300, [(100, "1"), (200, "1")],
        )

        self.assertEqual(
            [(row["start"], row["end"], row["status"]) for row in rows],
            [(100, 300, "healthy")],
        )

    def test_initial_problem_is_marked(self):
        rows = build_first_record_intervals(
            self.item, "router", "Ping روتر",
            200, [(100, "0"), (150, "0")],
        )

        self.assertEqual(rows[0]["status"], "problem")
        self.assertTrue(rows[0]["initial_failure"])
        self.assertEqual(rows[0]["initial_failure_time"], 100)
        self.assertEqual(rows[0]["failure_state"], "ongoing")

    def test_ping_transition_requires_three_samples(self):
        rows = build_first_record_intervals(
            self.item, "router", "Ping روتر",
            500,
            [
                (100, "1"),
                (110, "1"),
                (120, "1"),
                (150, "0"),
                (160, "0"),
                (170, "0"),
                (200, "1"),
                (210, "1"),
                (220, "1"),
            ],
            confirm_samples=3,
        )

        self.assertEqual(
            [(row["start"], row["end"], row["status"]) for row in rows],
            [
                (100, 150, "healthy"),
                (150, 200, "problem"),
                (200, 401, "healthy"),
                (401, 500, "unknown"),
            ],
        )
        self.assertEqual(rows[1]["failure_state"], "recovered")

    def test_long_gap_creates_unknown_segment(self):
        rows = build_first_record_intervals(
            self.item, "nvr", "سرویس HTTP",
            600,
            [(100, "1"), (400, "0"), (450, "0")],
        )

        self.assertEqual(
            [(row["start"], row["end"], row["status"]) for row in rows],
            [
                (100, 281, "healthy"),
                (281, 400, "unknown"),
                (400, 600, "problem"),
            ],
        )

    def test_empty_history_returns_no_rows(self):
        self.assertEqual(
            build_first_record_intervals(
                self.item, "router", "Ping روتر", 200, []
            ),
            [],
        )


if __name__ == "__main__":
    unittest.main()
