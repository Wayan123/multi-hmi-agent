"""Adapters read real vendor files into the neutral model.

Fixtures are files shipped with the installed vendor software, read-only.
Expected values were read by hand from the XML.
"""

from pathlib import Path
import sys
import tempfile
import unittest
from xml.sax.saxutils import escape

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from hmi_agent.backends import read_project, UnsupportedProject  # noqa: E402

HAIWELL = Path("/mnt/c/Program Files (x86)/Haiwell/HaiwellScada3/SystemWindow/WIFI_SV.hwExport")
OMRON = Path("/mnt/c/Program Files (x86)/OMRON/NB-Designer/project/DemoProject_NB7W")
DELTA = Path("/mnt/c/Program Files (x86)/Delta Industrial Automation/DOPSoft 4.00.16/ScrEditApp/Example/DOP100_FullDemo.dpa")


@unittest.skipUnless(HAIWELL.exists(), "HaiwellScada3 not installed")
class HaiwellAdapterTests(unittest.TestCase):
    def setUp(self):
        self.project = read_project(HAIWELL)
        self.screen = self.project.screens[0]

    def test_screen_size_comes_from_the_window_record(self):
        self.assertEqual(self.project.backend, "haiwell")
        self.assertEqual((self.screen.name, self.screen.width, self.screen.height), ("WIFI", 480, 800))
        self.assertEqual(self.screen.background, (0xDD, 0xEC, 0xF4))

    def test_symbol_box_is_its_100_unit_base_scaled_by_the_matrix(self):
        item = next(i for i in self.screen.items if i.name == "BitSw_82_82")
        self.assertEqual(item.role, "button")
        self.assertEqual(item.binding, "$ModifyLAN1")
        self.assertAlmostEqual(item.left, 374.52, places=2)
        self.assertAlmostEqual(item.top, 402.48, places=2)
        self.assertAlmostEqual(item.width, 68.0, places=1)
        self.assertAlmostEqual(item.height, 32.0, places=1)

    def test_text_block_keeps_its_caption_and_colours(self):
        item = next(i for i in self.screen.items if i.vendor_type == "TxtBlock" and i.text == "IP地址")
        self.assertEqual(item.role, "text")
        self.assertEqual(item.fore_color, (0, 0, 0))
        self.assertIsNone(item.font_px, "Haiwell font-size unit is not established")

    def test_transparent_text_fill_is_not_treated_as_a_background(self):
        # HWBackColor is set, but the drawn textBlock has fill-opacity="0";
        # the vendor thumbnail shows no grey box behind "IP Address".
        item = next(i for i in self.screen.items if i.vendor_type == "TxtBlock" and i.text == "IP地址")
        self.assertIsNone(item.back_color)

    def test_items_inside_groups_are_read_with_the_group_transform_applied(self):
        # The four IP octet fields sit in Grp_* elements, each with its own matrix.
        octets = sorted((i for i in self.screen.items if i.binding and i.binding.startswith("$WiFiIP")),
                        key=lambda i: i.binding)
        self.assertEqual([i.binding for i in octets], ["$WiFiIP1", "$WiFiIP2", "$WiFiIP3", "$WiFiIP4"])
        self.assertTrue(all(i.measured for i in octets))
        # Left to right, inside the 480 px window, on one row.
        lefts = [i.left for i in octets]
        self.assertEqual(lefts, sorted(lefts))
        self.assertTrue(all(0 <= i.left and i.right <= 480 for i in octets))
        self.assertEqual(len({round(i.top) for i in octets}), 1)


@unittest.skipUnless(OMRON.exists(), "NB-Designer demo not installed")
class OmronNbAdapterTests(unittest.TestCase):
    def setUp(self):
        self.project = read_project(OMRON / "DemoProject_NB7W.nbp")
        self.check3 = next(s for s in self.project.screens if s.name == "Check3")

    def test_project_file_leads_to_every_window_of_its_hmi(self):
        self.assertEqual(self.project.backend, "omron-nb")
        self.assertEqual(len(self.project.screens), 18)
        self.assertEqual((self.check3.width, self.check3.height), (800, 480))

    def test_parts_carry_role_geometry_and_address(self):
        nd0 = next(i for i in self.check3.items if i.name == "ND0")
        self.assertEqual((nd0.role, nd0.left, nd0.top, nd0.width, nd0.height), ("display", 335, 85, 145, 70))
        self.assertEqual(nd0.binding, "LW 0")
        sb1 = next(i for i in self.check3.items if i.name == "SB1")
        self.assertEqual((sb1.role, sb1.binding), ("button", "W_bit 1.00"))

    def test_drawn_text_uses_start_and_end_points(self):
        txt = next(i for i in self.check3.items if i.name == "TXT0")
        self.assertEqual((txt.role, txt.text), ("text", "I/O Check"))
        self.assertEqual((txt.left, txt.top, txt.width, txt.height), (181, 20, 253, 55))

    def test_reading_the_screen_file_directly_gives_the_same_windows(self):
        direct = read_project(OMRON / "HMI0" / "HMI0.whe")
        self.assertEqual([s.name for s in direct.screens], [s.name for s in self.project.screens])


class SyntheticProjectTests(unittest.TestCase):
    """Minimal files with the element names seen in real projects; no vendor software needed."""

    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name)

    def write(self, name, text):
        path = self.root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")
        return path

    def test_omron_reports_screen_files_it_could_not_read(self):
        self.write("HMI0/HMI0.whe", '<?xml version="1.0"?><HMI><Window Name="W"><Parts>'
                   '<Part Name="SB" Type="Set Bit"/><Part Name="FK" Type="Function Key"/></Parts></Window></HMI>')
        path = self.write("p.nbp", '<NBProject><HMI URL=".\\HMI0\\HMI0.whe"/><HMI URL=".\\HMI1\\HMI1.whe"/>'
                                   '<HMI URL="..\\other.whe"/></NBProject>')
        project = read_project(path)
        self.assertEqual([s.name for s in project.screens], ["W"])
        self.assertEqual(project.missing_screens, [".\\HMI1\\HMI1.whe", "..\\other.whe"])
        self.assertEqual([(i.name, i.writes, i.binding) for i in project.screens[0].items],
                         [("SB", True, None), ("FK", False, None)])

    def test_haiwell_switch_binding_is_the_tag_it_writes(self):
        symbols = "".join(f'<g sym-type="{kind}" id="{name}" {attrs}/>' for name, kind, attrs in [
            ("ok", "BitSw", 'LockVar="$Sim.Lock" WrtVar="$Sim.Start"'),
            ("locked", "BitSw", 'LockVar="$Sim.Lock" WrtVar=""'),
            ("direct", "WordSw", 'WrtVar="" WrtVar-UseAddr="true"'),
            ("page", "WinOpBtn", 'LockVar=""')])
        document = escape(f'<svg xmlns="http://www.w3.org/2000/svg">{symbols}</svg>')
        path = self.write("s.hwExport", "<HwExportModel><Windows><DicWinAndDoc><SerializableDictionary><value>"
                          "<WindowAndDocumentModel><Window><Name>S</Name><Width>800</Width><Height>480</Height></Window>"
                          f"<WindowDocument><Document>{document}</Document></WindowDocument></WindowAndDocumentModel>"
                          "</value></SerializableDictionary></DicWinAndDoc></Windows></HwExportModel>")
        items = read_project(path).screens[0].items
        self.assertEqual([(i.name, i.writes, i.binding) for i in items],
                         [("ok", True, "$Sim.Start"), ("locked", True, None),
                          ("direct", False, None), ("page", False, None)])


class BackendSelectionTests(unittest.TestCase):
    @unittest.skipUnless(DELTA.exists(), "DOPSoft not installed")
    def test_binary_project_formats_are_refused_with_the_reason(self):
        with self.assertRaises(UnsupportedProject) as ctx:
            read_project(DELTA)
        self.assertIn("DOPSoft", str(ctx.exception))

    def test_unknown_file_is_refused(self):
        with self.assertRaises(UnsupportedProject):
            read_project(Path(__file__))


if __name__ == "__main__":
    unittest.main()
