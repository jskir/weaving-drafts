import unittest

from weaving import draft as ops
from weaving.plan import plan

RED, BLUE = "#ff0000", "#0000ff"


def two_color_draft():
    """Four ends and picks; end 1 red, the other ends the default."""
    return ops.set_color(ops.new_draft(ends=4, picks=4), "threading", 1, 1, RED)


class PlanTest(unittest.TestCase):
    def test_warp_length_allows_for_hems_cut_lines_take_up_and_loom_waste(self):
        result = plan(two_color_draft(), {
            "sett": 10, "ppi": 10, "length_from": "size", "length": 70, "hem": 1,
            "items": 2, "cut_picks": 3, "sampling": True,
        })
        expected = 2 * 72 * 1.1 + 0.3 * 1.1 + 13 + 10 + 18
        self.assertAlmostEqual(result["warp_length"], expected / 36)
        self.assertEqual(result["picks"], 700)

    def test_fringe_is_unwoven_so_has_no_take_up_or_weft(self):
        settings = {"ppi": 10, "length_from": "size", "length": 10, "finish": "fringe",
                    "fringe": 5}
        result = plan(two_color_draft(), settings)
        self.assertAlmostEqual(result["warp_length"], (10 * 1.1 + 10 + 23) / 36)
        self.assertAlmostEqual(result["weft_total"], 100 * result["reed_width"] / 36)

    def test_size_gives_ends_colors_and_floating_selvedges(self):
        result = plan(two_color_draft(), {"width_from": "size", "width": 2, "sett": 5})
        self.assertEqual((result["ends"], result["total_ends"]), (11, 13))
        self.assertAlmostEqual(result["reed_width"], 2.2)
        counts = {yarn["color"]: yarn["ends"] for yarn in result["warp"]}
        # Ends 1, 5 and 9 are red, plus the selvedge beside end 1.
        self.assertEqual(counts, {RED: 4, ops.DEFAULT_WARP: 9})
        self.assertIn("11 ends is 2 draft repeats plus 3 ends.", result["notes"])

    def test_draft_gives_size_on_loom_and_washed(self):
        result = plan(two_color_draft(), {"sett": 2, "ppi": 4, "width_repeats": 11,
                                          "length_repeats": 10})
        self.assertAlmostEqual(result["woven"][0], 20)
        self.assertAlmostEqual(result["woven"][1], 10)
        self.assertAlmostEqual(result["washed"][0], 18)

    def test_separate_hem_yarn_and_cones(self):
        result = plan(two_color_draft(), {
            "hem_weft": "separate", "hem": 1, "hem_ppi": 30, "hem_cone": 5,
            "warp_cone": 1,
        })
        self.assertAlmostEqual(result["hem_yarn"]["amount"], 60 * result["reed_width"] / 36)
        self.assertEqual(result["hem_yarn"]["cones"], 1)
        self.assertAlmostEqual(result["weft_total"], 4 * result["reed_width"] / 36)
        self.assertEqual(result["warp"][-1]["cones"], 2)

    def test_metric_matches_imperial(self):
        imperial = plan(two_color_draft(), {"sett": 20, "ppi": 20, "reed": 10})
        metric = plan(two_color_draft(), {
            "units": "metric", "sett": 20 / 2.54, "ppi": 20 / 2.54, "reed": 100 / 2.54,
        })
        self.assertAlmostEqual(metric["warp_length"], imperial["warp_length"] * 0.9144)
        self.assertAlmostEqual(metric["weft_total"], imperial["weft_total"] * 0.9144)
        self.assertEqual(metric["sleying"], imperial["sleying"])

    def test_sleying_repeats_across_the_dents(self):
        sleying = plan(two_color_draft(), {"sett": 15, "reed": 10, "floating": False})["sleying"]
        self.assertEqual(sleying["pattern"], [1, 2])
        self.assertEqual(sleying["dents"], 3)

    def test_bad_settings_are_rejected(self):
        for settings in ({"sett": 0}, {"ppi": "20"}, {"items": 1.5}, {"units": "furlongs"},
                         {"width_shrinkage": 100}, {"nope": 1}):
            with self.subTest(settings=settings), self.assertRaises(ops.DraftError):
                plan(two_color_draft(), settings)


if __name__ == "__main__":
    unittest.main()
