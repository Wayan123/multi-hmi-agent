"""Inspect real vendor .hwExport files through the public summary function.

Reads the installed HaiwellScada3 files read-only; skips if the installation
is absent. Expected values were read by hand from WIFI_SV.hwExport.
"""

from pathlib import Path
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools" / "haiwell"))

from hwexport import summarize  # noqa: E402

VENDOR = Path("/mnt/c/Program Files (x86)/Haiwell/HaiwellScada3/SystemWindow")


@unittest.skipUnless((VENDOR / "WIFI_SV.hwExport").exists(), "HaiwellScada3 not installed")
class HwExportSummaryTests(unittest.TestCase):
    def test_reads_window_size_and_symbol_variable_bindings(self):
        s = summarize(VENDOR / "WIFI_SV.hwExport")
        self.assertEqual(s["format_version"], 3)
        window = s["windows"][0]
        self.assertEqual((window["name"], window["width"], window["height"]), ("WIFI", 480, 800))
        bitsw = next(sym for sym in window["symbols"] if sym["hwkey"] == "BitSw_82_82")
        self.assertEqual(bitsw["type"], "BitSw")
        self.assertEqual(bitsw["bindings"], {"WrtVar": "$ModifyLAN1"})

    def test_resolves_variable_ids_to_names_and_types(self):
        s = summarize(VENDOR / "WIFI_SV.hwExport")
        self.assertEqual(s["variables_referenced"]["39"], {"name": "$WiFiIP1", "type": "USHORT"})

    def test_reports_empty_groups_and_tasks_instead_of_omitting_them(self):
        s = summarize(VENDOR / "WIFI_SV.hwExport")
        self.assertEqual(s["variable_groups"], [])
        self.assertEqual(s["tasks"], [])

    def test_rejects_file_that_is_not_an_hwexport(self):
        with self.assertRaises(ValueError):
            summarize(ROOT / "examples" / "haiwell" / "Haiwell_Conveyor_Test" / "tags.csv")


if __name__ == "__main__":
    unittest.main()
