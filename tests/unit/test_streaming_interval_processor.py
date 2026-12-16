import unittest

from application.reports.interval_builder import build_range_intervals
from application.reports.streaming_interval_processor import (
    StreamingIntervalProcessor,
)


class TestStreamingIntervalProcessor(unittest.TestCase):

    def setUp(self):
        self.item = {
            "itemid": "100",
            "_vehicle_id": "1050",
            "_vehicle_name": "Vehicle 1050",
        }

    def _stream(self, baseline, records, confirm_samples=1, chunks=None):
        processor = StreamingIntervalProcessor(
            self.item,
            "router",
            "Ping روتر",
            100,
            500,
            baseline=baseline,
            confirm_samples=confirm_samples,
        )

        result = []
        chunks = chunks if chunks is not None else [records]

        for chunk in chunks:
            result.extend(processor.feed(chunk))

        result.extend(processor.finish())
        return result

    def _reference(self, baseline, records, confirm_samples=1):
        return build_range_intervals(
            self.item,
            "router",
            "Ping روتر",
            100,
            500,
            baseline or {},
            {"100": records},
            confirm_samples=confirm_samples,
        )

    def _assert_equivalent(self, baseline, records, confirm_samples=1):
        expected = self._reference(
            baseline, records, confirm_samples
        )

        # پردازش یک‌جای تاریخچه
        actual = self._stream(
            baseline, records, confirm_samples
        )
        self.assertEqual(actual, expected)

        # پردازش قطعه‌ای با مرزهای متفاوت
        for split in range(len(records) + 1):
            chunks = [
                records[:split],
                records[split:],
            ]
            actual = self._stream(
                baseline, records, confirm_samples, chunks
            )
            self.assertEqual(
                actual,
                expected,
                "Mismatch at split index {}".format(split),
            )

        # پردازش تک‌نمونه‌ای
        chunks = [[record] for record in records]
        actual = self._stream(
            baseline, records, confirm_samples, chunks
        )
        self.assertEqual(actual, expected)

    def test_baseline_and_recovered_problem(self):
        self._assert_equivalent(
            {"100": (90, "1")},
            [(150, "0"), (200, "1")],
        )

    def test_initial_problem_without_baseline(self):
        self._assert_equivalent(
            {},
            [(120, "0"), (150, "0")],
        )

    def test_long_data_gap(self):
        self._assert_equivalent(
            {"100": (90, "1")},
            [(300, "0")],
        )

    def test_problem_baseline_without_new_samples(self):
        self._assert_equivalent(
            {"100": (90, "0")},
            [],
        )

    def test_stale_baseline(self):
        self._assert_equivalent(
            {"100": (100, "0")},
            [],
        )

    def test_problem_baseline_becomes_data_lost_after_stale_tail(self):
        self._assert_equivalent(
            {"100": (90, "0")},
            [],
        )

    def test_three_sample_transition_confirmation(self):
        self._assert_equivalent(
            {"100": (90, "1")},
            [
                (110, "0"), (120, "0"), (130, "0"),
                (140, "1"), (150, "1"), (160, "1"),
            ],
            confirm_samples=3,
        )

    def test_unknown_sample_resets_candidate(self):
        self._assert_equivalent(
            {"100": (90, "1")},
            [
                (110, "0"),
                (120, "0"),
                (130, "invalid"),
                (140, "0"),
                (150, "0"),
            ],
            confirm_samples=3,
        )

    def test_duplicate_at_chunk_boundary_is_ignored(self):
        records = [(120, "0"), (150, "0")]
        processor = StreamingIntervalProcessor(
            self.item, "router", "Ping روتر",
            100, 500, baseline={},
        )

        result = processor.feed(records[:1])
        result.extend(processor.feed(records[:1]))
        result.extend(processor.feed(records[1:]))
        result.extend(processor.finish())

        self.assertEqual(result, self._reference({}, records))

    def test_out_of_order_record_is_rejected(self):
        processor = StreamingIntervalProcessor(
            self.item, "router", "Ping روتر",
            100, 500, baseline={},
        )
        processor.feed([(150, "0")])

        with self.assertRaises(ValueError):
            processor.feed([(140, "0")])

    def test_feed_after_finish_is_rejected(self):
        processor = StreamingIntervalProcessor(
            self.item, "router", "Ping روتر",
            100, 500, baseline={},
        )
        processor.finish()

        with self.assertRaises(RuntimeError):
            processor.feed([(120, "0")])


if __name__ == "__main__":
    unittest.main()
