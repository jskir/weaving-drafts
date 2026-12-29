import unittest

from weaving import draft as ops
from weaving.session import DraftSession
from weaving.wif import from_wif, to_wif

# Hand-written: a 0-999 color range, comments, default colors and an extra section.
SAMPLE = """
[WIF]
Version=1.1
; a comment
[WEAVING]
Shafts=4
Treadles=6
Rising Shed=false
[WARP]
Threads=3
Color=1
[WEFT]
Threads=2
Color=2
[COLOR PALETTE]
Range=0,999
[COLOR TABLE]
1=999,0,0
2=0,0,999
[THREADING]
1=1
2=2
[TIEUP]
1=1,3
[TREADLING]
1=1
2=0
[WARP COLORS]
2=2
[NOTES]
1=Tea towels
"""


def wif(**sections):
    text = "[WIF]\nVersion=1.1\n[WARP]\nThreads=2\n[WEFT]\nThreads=2\n"
    for name, lines in sections.items():
        text += f"[{name}]\n{lines}\n"
    return text


class WifTest(unittest.TestCase):
    def test_round_trip_keeps_everything(self):
        d = ops.new_draft(shafts=8, treadles=10, ends=12, picks=9)
        d = ops.set_color(d, "threading", 2, 4, "#a23b2a")
        d = ops.set_color(d, "treadling", 9, 9, "#000000")
        d = ops.set_end(d, 5, None)
        d = ops.set_pick(d, 9, None)
        d = ops.set_tieup(d, 1, 1, False)
        self.assertEqual(from_wif(to_wif(d))[0], d)

    def test_reads_colors_and_keeps_sinking_shed_marks(self):
        d, notes = from_wif(SAMPLE)
        self.assertEqual(d.threading, (1, 2, None))
        self.assertEqual(d.treadling, (1, None))
        self.assertEqual(d.tieup[0], (1, 3))
        self.assertEqual(d.treadles, 6)
        self.assertEqual(d.warp_colors, ("#ff0000", "#0000ff", "#ff0000"))
        self.assertEqual(d.weft_colors, ("#0000ff",) * 2)
        self.assertIn("sinking-shed", notes[0])
        self.assertIn("notes", notes[-1])

    def test_unused_extra_shafts_and_treadles_are_accepted(self):
        d, _ = from_wif(wif(WEAVING="Shafts=16\nTreadles=14", THREADING="1=8"))
        self.assertEqual((d.shafts, d.treadles), (8, 10))

    def test_refuses_what_it_cannot_represent(self):
        for text, reason in (
            ("hello", "not a WIF"),
            (wif(THREADING="1=9"), "9 shafts"),
            (wif(TREADLING="1=11"), "11 treadles"),
            (wif(TIEUP="1=12"), "12 shafts"),
            (wif(THREADING="1=1,2"), "more than one shaft"),
            (wif(TREADLING="1=1,2"), "more than one treadle"),
            (wif(LIFTPLAN="1=1,2"), "liftplan"),
            (wif(THREADING="2401=1"), "2401 ends"),
            (wif(THREADING="1=x"), "expected a number"),
        ):
            with self.subTest(reason), self.assertRaisesRegex(ops.DraftError, reason):
                from_wif(text)

    def test_opening_can_be_undone_and_a_bad_file_changes_nothing(self):
        session = DraftSession()
        original = session.draft
        with self.assertRaises(ops.DraftError):
            session.open_wif("hello")
        self.assertFalse(session.state()["can_undo"])
        session.open_wif(SAMPLE)
        self.assertEqual(session.undo(), original)


if __name__ == "__main__":
    unittest.main()
