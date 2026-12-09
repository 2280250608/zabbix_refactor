import unittest

from application.provisioning.tracker import ProvisioningTracker


class ProvisioningTrackerTests(unittest.TestCase):

    def test_registers_only_supported_created_resources(self):
        tracker = ProvisioningTracker()

        self.assertTrue(tracker.register_created("interface", "10"))
        self.assertTrue(tracker.register_created("item", "20"))
        self.assertTrue(tracker.register_created("trigger", "30"))

        self.assertEqual(len(tracker.created_resources()), 3)

    def test_duplicate_registration_is_ignored(self):
        tracker = ProvisioningTracker()

        self.assertTrue(tracker.register_created("item", "20"))
        self.assertFalse(tracker.register_created("item", "20"))
        self.assertEqual(len(tracker.created_resources()), 1)

    def test_rollback_order_prioritizes_resource_types(self):
        tracker = ProvisioningTracker()
        tracker.register_created("interface", "10")
        tracker.register_created("item", "20")
        tracker.register_created("trigger", "30")
        tracker.register_created("item", "21")
        tracker.register_created("trigger", "31")

        self.assertEqual(
            tracker.rollback_order(),
            [
                {"type": "trigger", "id": "31"},
                {"type": "trigger", "id": "30"},
                {"type": "item", "id": "21"},
                {"type": "item", "id": "20"},
                {"type": "interface", "id": "10"},
            ],
        )

    def test_rejects_unknown_resource_type(self):
        tracker = ProvisioningTracker()

        with self.assertRaises(ValueError):
            tracker.register_created("host", "40")

    def test_rejects_empty_resource_id(self):
        tracker = ProvisioningTracker()

        with self.assertRaises(ValueError):
            tracker.register_created("item", " ")

    def test_manual_review_is_tracked(self):
        tracker = ProvisioningTracker()

        tracker.mark_manual_review(
            "Creation outcome is ambiguous",
            "item",
            "20",
        )

        self.assertTrue(tracker.requires_manual_review)
        self.assertEqual(tracker.manual_reviews[0]["id"], "20")

    def test_rollback_errors_are_separate(self):
        tracker = ProvisioningTracker()
        tracker.record_rollback_error("item", "20", "Delete denied")

        self.assertEqual(len(tracker.rollback_errors), 1)
        self.assertFalse(tracker.requires_manual_review)


if __name__ == "__main__":
    unittest.main()
