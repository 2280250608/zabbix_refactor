"""
تست‌های Repository وضعیت هشدار Reboot و Overnight.
هدف: بررسی خواندن، ذخیره اتمیک، حفظ داده‌های اضافی و اعتبارسنجی ورودی‌ها.
وابستگی‌ها: unittest و فایل موقت محلی.
محدودیت: هیچ فایل پروژه واقعی یا سرویس خارجی در این تست‌ها استفاده نمی‌شود.
"""

import json
import tempfile
import unittest
from pathlib import Path

from infrastructure.persistence.json_store import PersistenceError
from infrastructure.persistence.reboot_alert_state_repository import (
    RebootAlertStateRepository,
)


class RebootAlertStateRepositoryTests(unittest.TestCase):

    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.path = Path(self.temp_dir.name) / "reboot_state.json"
        self.repository = RebootAlertStateRepository(path=self.path)

    def tearDown(self):
        self.temp_dir.cleanup()

    def test_missing_file_returns_empty_state(self):
        self.assertEqual(self.repository.get_all(), {"vehicles": {}})

    def test_save_and_read_vehicle(self):
        record = {
            "last_sample_clock": 100,
            "last_sample_uptime": 50,
            "custom_field": "preserve",
        }

        self.repository.save_vehicle("1050", record)

        self.assertEqual(self.repository.get_vehicle("1050"), record)

    def test_preserves_other_vehicles(self):
        self.repository.save_vehicle("1050", {"value": 1})
        self.repository.save_vehicle("1051", {"value": 2})

        state = self.repository.get_all()

        self.assertEqual(state["vehicles"]["1050"]["value"], 1)
        self.assertEqual(state["vehicles"]["1051"]["value"], 2)

    def test_preserves_unknown_top_level_fields(self):
        self.path.write_text(
            json.dumps({
                "metadata": {"version": 7},
                "vehicles": {"1050": {"custom": "keep"}},
            }),
            encoding="utf-8",
        )

        self.repository.save_vehicle("1051", {"value": 2})

        state = self.repository.get_all()
        self.assertEqual(state["metadata"], {"version": 7})
        self.assertEqual(state["vehicles"]["1050"]["custom"], "keep")

    def test_update_vehicle_preserves_unknown_record_fields(self):
        self.repository.save_vehicle(
            "1050",
            {"last_sample_clock": 100, "custom_field": "keep"},
        )

        def updater(record):
            record["last_sample_clock"] = 200
            return record

        result = self.repository.update_vehicle("1050", updater)

        self.assertEqual(result["last_sample_clock"], 200)
        self.assertEqual(result["custom_field"], "keep")

    def test_update_vehicle_creates_missing_record(self):
        result = self.repository.update_vehicle(
            "1050",
            lambda record: {"initialized": True},
        )

        self.assertEqual(result, {"initialized": True})

    def test_missing_vehicle_returns_none(self):
        self.assertIsNone(self.repository.get_vehicle("1050"))

    def test_rejects_non_numeric_vehicle_id(self):
        with self.assertRaises(ValueError):
            self.repository.get_vehicle("vehicle-1050")

    def test_rejects_non_dictionary_record(self):
        with self.assertRaises(TypeError):
            self.repository.save_vehicle("1050", [])

    def test_rejects_invalid_vehicles_container(self):
        self.path.write_text(
            json.dumps({"vehicles": []}),
            encoding="utf-8",
        )

        with self.assertRaises(PersistenceError):
            self.repository.get_all()

    def test_rejects_non_dictionary_updater_result(self):
        with self.assertRaises(TypeError):
            self.repository.update_vehicle("1050", lambda record: [])

    def test_does_not_modify_returned_record_by_reference(self):
        self.repository.save_vehicle("1050", {"value": 1})

        record = self.repository.get_vehicle("1050")
        record["value"] = 999

        self.assertEqual(
            self.repository.get_vehicle("1050")["value"],
            1,
        )


if __name__ == "__main__":
    unittest.main()
