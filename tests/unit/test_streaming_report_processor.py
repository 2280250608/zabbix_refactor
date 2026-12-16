import unittest

from application.reports.streaming_report_processor import (
    StreamingReportProcessor,
)


class FakeReportRepository:

    def __init__(self, chunks_by_type):
        self.chunks_by_type = chunks_by_type
        self.calls = []

    def iter_history_chunks(
        self, item_ids, history_type, start, end, **kwargs
    ):
        self.calls.append({
            "item_ids": list(item_ids),
            "history_type": history_type,
            "start": start,
            "end": end,
            "options": kwargs,
        })
        return iter(self.chunks_by_type.get(history_type, []))


class TestStreamingReportProcessor(unittest.TestCase):

    def setUp(self):
        self.items = [
            {
                "itemid": "100",
                "value_type": 0,
                "_equipment": "router",
                "_check_label": "Ping روتر",
                "_vehicle_id": "1050",
                "_vehicle_name": "Vehicle 1050",
            },
            {
                "itemid": "200",
                "value_type": 3,
                "_equipment": "router",
                "_check_label": "Ping روتر دوم",
                "_vehicle_id": "1050",
                "_vehicle_name": "Vehicle 1050",
            },
            {
                "itemid": "300",
                "value_type": 1,
                "_equipment": "nvr",
                "_check_label": "NVR",
            },
        ]

    def test_groups_history_types_and_processes_each_item(self):
        repository = FakeReportRepository({
            0: [{
                "start": 100,
                "end": 200,
                "records": [
                    {"itemid": "100", "clock": 120, "value": "1"},
                    {"itemid": "100", "clock": 150, "value": "0"},
                ],
                "truncated": False,
            }],
            3: [{
                "start": 100,
                "end": 200,
                "records": [
                    {"itemid": "200", "clock": 130, "value": "1"},
                ],
                "truncated": False,
            }],
        })

        processor = StreamingReportProcessor(
            repository, self.items, 100, 200
        )
        intervals, truncated = processor.run()

        self.assertFalse(truncated)
        self.assertEqual(set(intervals), {"100", "200"})
        self.assertEqual(
            [call["history_type"] for call in repository.calls],
            [0, 3],
        )
        self.assertEqual(
            [(row["start"], row["end"], row["status"])
             for row in intervals["100"]],
            [(120, 150, "healthy"), (150, 200, "problem")],
        )
        self.assertEqual(
            [(row["start"], row["end"], row["status"])
             for row in intervals["200"]],
            [(130, 200, "healthy")],
        )

    def test_truncated_flag_is_aggregated(self):
        repository = FakeReportRepository({
            0: [{
                "records": [],
                "truncated": True,
            }],
            3: [{
                "records": [],
                "truncated": False,
            }],
        })

        processor = StreamingReportProcessor(
            repository, self.items, 100, 200
        )
        intervals, truncated = processor.run()

        self.assertTrue(truncated)
        self.assertEqual(
            [(row["status"], row["start"], row["end"])
             for row in intervals["100"]],
            [("unknown", 100, 200)],
        )
        self.assertEqual(
            [(row["status"], row["start"], row["end"])
             for row in intervals["200"]],
            [("unknown", 100, 200)],
        )

    def test_baselines_are_passed_to_individual_processors(self):
        repository = FakeReportRepository({0: [{
            "records": [],
            "truncated": False,
        }]})

        processor = StreamingReportProcessor(
            repository,
            [self.items[0]],
            100,
            200,
            baselines={"100": (90, "0")},
        )
        intervals, _ = processor.run()

        self.assertEqual(
            [(row["start"], row["end"], row["status"])
             for row in intervals["100"]],
            [(100, 200, "problem")],
        )
        self.assertTrue(intervals["100"][0]["carried_from_before"])

    def test_tracks_last_data_clock_and_history_record_count(self):
        repository = FakeReportRepository({
            0: [{
                "records": [
                    {"itemid": "100", "clock": 120, "value": "1"},
                    {"itemid": "100", "clock": 150, "value": "0"},
                ],
                "truncated": False,
            }],
        })

        processor = StreamingReportProcessor(
            repository,
            [dict(self.items[0], lastclock=0)],
            100,
            200,
            baselines={"100": (110, "0")},
        )
        processor.run()

        self.assertEqual(processor.last_data_clocks["100"], 150)
        self.assertEqual(processor.history_record_count, 2)

    def test_valid_lastclock_keeps_existing_precedence(self):
        repository = FakeReportRepository({
            0: [{
                "records": [
                    {"itemid": "100", "clock": 150, "value": "1"},
                ],
                "truncated": False,
            }],
        })

        processor = StreamingReportProcessor(
            repository,
            [dict(self.items[0], lastclock=130)],
            100,
            200,
        )
        processor.run()

        self.assertEqual(processor.last_data_clocks["100"], 130)

    def test_detects_severe_network_instability_and_merges_overlapping_windows(self):
        values = ["0", "100", "0", "100", "0", "100"]
        records = [
            {"itemid": "100", "clock": 100 + index * 60, "value": value}
            for index, value in enumerate(values)
        ]
        repository = FakeReportRepository({
            0: [{"records": records, "truncated": False}],
        })

        processor = StreamingReportProcessor(
            repository, [self.items[0]], 100, 500
        )
        processor.run()

        self.assertEqual(repository.calls[0]["start"], 0)
        events = processor.severe_network_events["100"]
        self.assertEqual(len(events), 1)
        self.assertEqual(events[0]["start"], 100)
        self.assertEqual(events[0]["end"], 400)
        self.assertEqual(events[0]["transitions"], 4)
        self.assertEqual(events[0]["sample_count"], 5)

    def test_closes_severe_event_when_history_gap_exceeds_180_seconds(self):
        values = [
            (100, "0"),
            (160, "100"),
            (220, "0"),
            (280, "100"),
            (340, "0"),
            (600, "0"),
            (660, "100"),
            (720, "0"),
            (780, "100"),
            (840, "0"),
        ]
        records = [
            {"itemid": "100", "clock": clock, "value": value}
            for clock, value in values
        ]
        repository = FakeReportRepository({
            0: [{"records": records, "truncated": False}],
        })

        processor = StreamingReportProcessor(
            repository, [self.items[0]], 100, 900
        )
        processor.run()

        events = processor.severe_network_events["100"]
        self.assertEqual(len(events), 2)
        self.assertEqual(
            [(event["start"], event["end"]) for event in events],
            [(100, 340), (600, 840)],
        )

    def _active_severe_processor(self):
        processor = StreamingReportProcessor(
            FakeReportRepository({}), [self.items[0]], 100, 1000
        )
        for index, value in enumerate(["0", "100", "0", "100", "0"]):
            processor._feed_severe_sample(
                "100",
                {"clock": 100 + index * 60, "value": value},
            )
        self.assertIn("100", processor.active_severe_events)
        return processor

    def test_severe_event_closes_after_four_identical_stable_samples(self):
        processor = self._active_severe_processor()

        for clock in (400, 460, 520):
            processor._feed_severe_sample(
                "100", {"clock": clock, "value": "0"}
            )
            self.assertIn("100", processor.active_severe_events)

        processor._feed_severe_sample(
            "100", {"clock": 580, "value": "0"}
        )

        self.assertNotIn("100", processor.active_severe_events)
        event = processor.severe_network_events["100"][0]
        self.assertEqual(event["end"], 400)

    def test_severe_recovery_counter_resets_when_state_changes(self):
        processor = self._active_severe_processor()

        for clock, value in (
            (400, "0"),
            (460, "0"),
            (520, "10"),
            (580, "0"),
            (640, "0"),
            (700, "0"),
        ):
            processor._feed_severe_sample(
                "100", {"clock": clock, "value": value}
            )
            self.assertIn("100", processor.active_severe_events)

        processor._feed_severe_sample(
            "100", {"clock": 760, "value": "0"}
        )
        self.assertNotIn("100", processor.active_severe_events)

    def test_four_identical_unstable_samples_do_not_close_severe_event(self):
        processor = self._active_severe_processor()

        for clock in (400, 460, 520, 580):
            processor._feed_severe_sample(
                "100", {"clock": clock, "value": "10"}
            )

        self.assertIn("100", processor.active_severe_events)
        self.assertEqual(processor.severe_network_events.get("100"), None)

    def test_invalid_item_id_is_rejected(self):
        with self.assertRaises(ValueError):
            StreamingReportProcessor(
                FakeReportRepository({}),
                [{"itemid": "invalid", "value_type": 0}],
                100,
                200,
            )

    def test_invalid_range_is_rejected(self):
        with self.assertRaises(ValueError):
            StreamingReportProcessor(
                FakeReportRepository({}),
                [],
                200,
                100,
            )


if __name__ == "__main__":
    unittest.main()
