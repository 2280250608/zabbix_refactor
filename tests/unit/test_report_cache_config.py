# -*- coding: utf-8 -*-
import unittest

from infrastructure.configuration.schema import (
    ConfigurationError,
    get_report_cache_config,
    validate_config,
)


class ReportCacheConfigTests(unittest.TestCase):

    def test_defaults(self):
        result = get_report_cache_config({})
        self.assertEqual(result, {
            "enabled": True,
            "max_rows": 60000,
            "overlap_rows": 10000,
            "shift_rows": 50000,
            "live_refresh_seconds": 60,
            "max_reports": 8,
        })

    def test_partial_configuration(self):
        result = get_report_cache_config({
            "report_cache": {"max_reports": 3}
        })
        self.assertEqual(result["max_reports"], 3)
        self.assertEqual(result["max_rows"], 60000)

    def test_valid_configuration_passes_schema(self):
        config = {
            "zabbix": {
                "api_url": "http://127.0.0.1/zabbix/api_jsonrpc.php",
                "token_file": "/etc/zabbix/api_token",
            },
            "report_cache": {
                "enabled": True,
                "max_rows": 60000,
                "overlap_rows": 10000,
                "shift_rows": 50000,
                "live_refresh_seconds": 60,
                "max_reports": 8,
            },
        }
        self.assertIs(validate_config(config), config)

    def test_invalid_enabled(self):
        for value in (1, 0, "true", None):
            with self.subTest(value=value):
                with self.assertRaises(ConfigurationError):
                    get_report_cache_config({"report_cache": {"enabled": value}})

    def test_invalid_integer_fields(self):
        keys = (
            "max_rows", "overlap_rows", "shift_rows",
            "live_refresh_seconds", "max_reports",
        )
        for key in keys:
            for value in (True, False, 0, -1, 1.5, "10"):
                with self.subTest(key=key, value=value):
                    with self.assertRaises(ConfigurationError):
                        get_report_cache_config({
                            "report_cache": {key: value}
                        })

    def test_invalid_window_relationship(self):
        cases = (
            {"max_rows": 60000, "overlap_rows": 10000, "shift_rows": 40000},
            {"max_rows": 10000, "overlap_rows": 10000, "shift_rows": 1},
        )
        for values in cases:
            with self.subTest(values=values):
                with self.assertRaises(ConfigurationError):
                    get_report_cache_config({"report_cache": values})

    def test_invalid_section(self):
        for value in ("invalid", [], 10, None):
            with self.subTest(value=value):
                with self.assertRaises(ConfigurationError):
                    get_report_cache_config({"report_cache": value})


if __name__ == "__main__":
    unittest.main()
