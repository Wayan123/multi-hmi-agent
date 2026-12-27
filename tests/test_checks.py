"""Behaviour of the vendor-neutral layout checker. Expectations are hand-derived."""

from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from hmi_agent.model import Item, Screen  # noqa: E402
from hmi_agent.checks import check_project, check_screen  # noqa: E402


def screen(*items, width=800, height=480, background=(255, 255, 255)):
    return Screen(name="S", width=width, height=height, background=background, items=list(items))


def button(name, left, top, width=100, height=50, **kw):
    return Item(name=name, vendor_type="Btn", role="button", left=left, top=top,
                width=width, height=height, **kw)


def checks_of(issues):
    return sorted(issue["check"] for issue in issues)


class LayoutCheckTests(unittest.TestCase):
    def test_clean_screen_passes(self):
        report = check_screen(screen(button("Start", 20, 20, binding="$C.Start"),
                                     button("Stop", 140, 20, binding="$C.Stop")))
        self.assertEqual(report["verdict"], "pass")
        self.assertEqual(report["errors"], [])

    def test_item_past_the_screen_edge_is_an_error_with_a_fix(self):
        report = check_screen(screen(button("Edge", 750, 20, width=100)))
        self.assertEqual(report["verdict"], "fail")
        self.assertEqual(checks_of(report["errors"]), ["out_of_bounds"])
        self.assertIn("left", report["errors"][0]["fix"])

    def test_overlapping_controls_fail_but_text_on_a_shape_does_not(self):
        overlap = check_screen(screen(button("A", 20, 20), button("B", 60, 30)))
        self.assertEqual(checks_of(overlap["errors"]), ["overlap"])

        card = Item(name="Card", vendor_type="Rect", role="shape", left=10, top=10, width=300, height=200)
        label = Item(name="Title", vendor_type="Txt", role="text", left=20, top=20, width=100, height=30, text="Mesin")
        self.assertEqual(check_screen(screen(card, label))["errors"], [])

    def test_edge_to_edge_controls_do_not_count_as_overlapping(self):
        report = check_screen(screen(button("A", 20, 20, binding="x"), button("B", 120, 20, binding="y")))
        self.assertEqual(report["errors"], [])

    def test_identical_rectangles_are_reported_as_duplicates(self):
        report = check_screen(screen(button("A", 20, 20), button("B", 20, 20)))
        self.assertEqual(checks_of(report["errors"]), ["coincident"])

    def test_touch_target_below_40px_is_an_error_but_a_32px_field_is_only_a_warning(self):
        small = check_screen(screen(button("Tiny", 20, 20, width=30, height=30)))
        self.assertEqual(checks_of(small["errors"]), ["touch_target"])

        field = Item(name="Qty", vendor_type="Num", role="field", left=20, top=20,
                     width=80, height=20, binding="$C.Qty")
        report = check_screen(screen(field))
        self.assertEqual(report["errors"], [])
        self.assertEqual(checks_of(report["warnings"]), ["small_field"])

    def test_unbound_lamp_and_field_warn_but_a_navigation_button_does_not(self):
        lamp = Item(name="Run", vendor_type="Lamp", role="lamp", left=20, top=20, width=50, height=50)
        nav = button("Next", 100, 20)
        report = check_screen(screen(lamp, nav))
        self.assertEqual(checks_of(report["warnings"]), ["unbound"])
        self.assertEqual(report["warnings"][0]["items"], ["Run"])

    def test_unbound_switch_and_unmeasured_lamp_warn(self):
        switch = button("Start", 20, 20, writes=True)
        rotated = Item(name="Run", vendor_type="Lamp", role="lamp", left=None, top=None, width=None, height=None)
        report = check_screen(screen(switch, rotated))
        self.assertEqual([(w["check"], w["items"]) for w in report["warnings"]],
                         [("unbound", ["Start"]), ("unbound", ["Run"])])
        self.assertEqual(report["verdict"], "pass")

    def test_unknown_types_are_listed_and_the_summary_says_so(self):
        gauge = Item(name="G1", vendor_type="NewGauge", role="other", left=20, top=20, width=10, height=10, binding="x")
        project = check_project([screen(gauge)])
        self.assertEqual(project["screens"][0]["unclassified_items"], [{"name": "G1", "vendor_type": "NewGauge"}])
        self.assertIn("not fully checked", project["next_action"])
        self.assertNotIn("not fully checked", check_project([screen(button("Next", 20, 20))])["next_action"])

    def test_nothing_to_check_is_not_a_pass(self):
        empty = check_project([])
        self.assertEqual((empty["verdict"], empty["error_count"], checks_of(empty["errors"])),
                         ("fail", 1, ["no_screens"]))
        partial = check_project([screen(button("Next", 20, 20))], missing=["HMI1.whe"])
        self.assertEqual((partial["verdict"], checks_of(partial["errors"])), ("fail", ["missing_screen"]))
        self.assertIn("HMI1.whe", partial["errors"][0]["detail"])

    def test_shared_write_tag_is_information_not_an_issue(self):
        first = screen(button("Start", 20, 20, writes=True, binding="M0"))
        second = screen(button("Start2", 20, 20, writes=True, binding="M0"),
                        button("Popup", 200, 20, binding="M0"), button("Stop", 400, 20, writes=True, binding="M1"))
        report = check_project([first, second])
        self.assertEqual(report["shared_bindings"], [{"binding": "M0", "buttons": [
            {"screen": "S", "name": "Start"}, {"screen": "S", "name": "Start2"}]}])
        self.assertEqual((report["verdict"], report["error_count"], report["warning_count"]), ("pass", 0, 0))

    def test_low_contrast_text_warns_only_when_both_colours_are_known(self):
        grey = Item(name="Hint", vendor_type="Txt", role="text", left=20, top=20, width=100, height=30,
                    text="x", fore_color=(200, 200, 200), back_color=(255, 255, 255))
        self.assertEqual(checks_of(check_screen(screen(grey))["warnings"]), ["contrast"])

        unknown = Item(name="Hint", vendor_type="Txt", role="text", left=20, top=20, width=100, height=30,
                       text="x", fore_color=None, back_color=None)
        self.assertEqual(check_screen(screen(unknown))["warnings"], [])

    def test_backdrop_is_the_filled_item_under_the_text_centre_even_if_text_pokes_out(self):
        # Real Haiwell WIFI title: the text box is 1 px taller than its blue bar.
        bar = Item(name="Bar", vendor_type="Rect", role="shape", left=60, top=68, width=410, height=34,
                   back_color=(30, 152, 215))
        title = Item(name="Title", vendor_type="Txt", role="text", left=192, top=71, width=147, height=32,
                     text="WLAN", fore_color=(255, 255, 255))
        report = check_screen(screen(bar, title, background=(221, 236, 244)))
        self.assertEqual(report["warnings"], [])

    def test_text_inherits_the_screen_background_for_contrast(self):
        white_on_white = Item(name="Ghost", vendor_type="Txt", role="text", left=20, top=20,
                              width=100, height=30, text="x", fore_color=(255, 255, 255))
        self.assertEqual(checks_of(check_screen(screen(white_on_white))["warnings"]), ["contrast"])

    def test_small_known_font_warns_and_unknown_font_is_silent(self):
        tiny = Item(name="T", vendor_type="Txt", role="text", left=20, top=20, width=100, height=30,
                    text="x", font_px=9)
        self.assertEqual(checks_of(check_screen(screen(tiny))["warnings"]), ["small_font"])
        unknown = Item(name="T", vendor_type="Txt", role="text", left=20, top=20, width=100, height=30, text="x")
        self.assertEqual(check_screen(screen(unknown))["warnings"], [])

    def test_duplicate_names_warn(self):
        report = check_screen(screen(button("Same", 20, 20, binding="a"), button("Same", 200, 20, binding="b")))
        self.assertEqual(checks_of(report["warnings"]), ["duplicate_name"])

    def test_items_without_known_geometry_are_counted_not_checked(self):
        ghost = Item(name="G", vendor_type="Group", role="other", left=None, top=None, width=None, height=None)
        report = check_screen(screen(ghost))
        self.assertEqual(report["verdict"], "pass")
        self.assertEqual(report["unmeasured_items"], ["G"])


if __name__ == "__main__":
    unittest.main()
