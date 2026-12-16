import unittest

from application.health.network_instability import (
    analyze_network_instability,
)


class NetworkInstabilityTests(unittest.TestCase):
    def samples(self, values):
        return [
            {"clock": 100 + index * 60, "value": value}
            for index, value in enumerate(values)
        ]

    def test_detects_three_or_more_transitions(self):
        result = analyze_network_instability(
            self.samples([100, 0, 100, 0, 100])
        )
        self.assertTrue(result["severe"])
        self.assertEqual(result["transitions"], 4)
        self.assertEqual(result["start_clock"], 100)
        self.assertEqual(result["end_clock"], 340)

    def test_three_transitions_is_severe(self):
        result = analyze_network_instability(
            self.samples([0, 100, 0, 100, 100])
        )
        self.assertTrue(result["severe"])
        self.assertEqual(result["transitions"], 3)

    def test_two_transitions_is_not_severe(self):
        result = analyze_network_instability(
            self.samples([0, 100, 100, 0, 0])
        )
        self.assertFalse(result["severe"])
        self.assertEqual(result["transitions"], 2)

    def test_unstable_samples_are_counted_as_transitions(self):
        result = analyze_network_instability(
            self.samples([0, 100, 50, 0, 100])
        )
        self.assertTrue(result["severe"])
        self.assertEqual(result["transitions"], 4)

    def test_all_three_statuses_participate_in_transitions(self):
        result = analyze_network_instability(
            self.samples([100, 0, 10, 0, 40])
        )
        self.assertTrue(result["severe"])
        self.assertEqual(result["transitions"], 4)

    def test_requires_five_samples(self):
        result = analyze_network_instability(
            self.samples([0, 100, 0, 100])
        )
        self.assertFalse(result["severe"])
        self.assertEqual(result["sample_count"], 4)

    def test_uses_only_last_five_samples(self):
        result = analyze_network_instability(
            self.samples([0, 100, 0, 100, 0, 0])
        )
        self.assertTrue(result["severe"])
        self.assertEqual(result["transitions"], 3)
        self.assertEqual(result["sample_count"], 5)

    def test_invalid_values_do_not_create_transitions(self):
        result = analyze_network_instability(
            self.samples([0, 100, "invalid", 0, 100])
        )
        self.assertFalse(result["severe"])
        self.assertEqual(result["transitions"], 2)


if __name__ == "__main__":
    unittest.main()
