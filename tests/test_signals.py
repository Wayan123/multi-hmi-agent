"""The shared conveyor signal map stays consistent with the Haiwell tag list."""

import csv
from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[1]
SIGNALS = ROOT / "examples" / "conveyor" / "signals.csv"
TAGS = ROOT / "examples" / "haiwell" / "Haiwell_Conveyor_Test" / "tags.csv"

FIXED = ["signal", "direction", "type", "hmi_tag"]
VENDORS = {"mitsubishi_gx2", "siemens_tia", "omron_cx", "omron_sysmac", "codesys",
           "schneider_m221", "delta_wplsoft", "outseal", "haiwell_plc"}


def read(path):
    with path.open(newline="", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        return reader.fieldnames, list(reader)


class SignalMapTests(unittest.TestCase):
    def setUp(self):
        self.header, self.rows = read(SIGNALS)
        self.tags = {row["Name"] for row in read(TAGS)[1]}

    def test_header_has_fixed_columns_then_known_vendors(self):
        self.assertEqual(self.header[:4], FIXED)
        vendors = self.header[4:]
        self.assertTrue(vendors)
        self.assertEqual(len(vendors), len(set(vendors)))
        self.assertLessEqual(set(vendors), VENDORS, set(vendors) - VENDORS)

    def test_hmi_tags_exist_in_haiwell_tag_list(self):
        used = [r["hmi_tag"] for r in self.rows if r["hmi_tag"]]
        self.assertTrue(used)
        self.assertEqual(sorted(set(used) - self.tags), [])
        self.assertEqual(len(used), len(set(used)), "one HMI tag bound to two signals")

    def test_signal_names_unique(self):
        names = [r["signal"] for r in self.rows]
        self.assertEqual(len(names), len(set(names)))
        self.assertTrue(all(names))

    def test_direction_is_known(self):
        for r in self.rows:
            self.assertIn(r["direction"], {"in", "out", "internal"}, r["signal"])

    def test_address_cells_are_empty_or_clean(self):
        for r in self.rows:
            for vendor in self.header[4:]:
                cell = r[vendor]
                self.assertIsNotNone(cell, f"{r['signal']}: short row")
                self.assertEqual(cell, cell.strip(), f"{r['signal']}/{vendor}: {cell!r}")
                self.assertNotRegex(cell, r"\s", f"{r['signal']}/{vendor}: {cell!r}")

    def test_no_vendor_reuses_an_address_for_two_physical_signals(self):
        physical = [r for r in self.rows if r["direction"] in {"in", "out"}]
        for vendor in self.header[4:]:
            cells = [r[vendor] for r in physical if r[vendor]]
            self.assertEqual(len(cells), len(set(cells)), vendor)


if __name__ == "__main__":
    unittest.main()
