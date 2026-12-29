import unittest

from weaving import draft as ops
from weaving.session import DraftSession

RED, BLUE, GREEN, BLACK = "#ff0000", "#0000ff", "#00ff00", "#000000"


def colored_run(axis):
    """Four threads on 1-2-3-4, each a different color."""
    d = ops.new_draft(ends=4, picks=4)
    for n, color in enumerate((RED, BLUE, GREEN, BLACK), start=1):
        d = ops.set_color(d, axis, n, n, color)
    return d


class DrawdownTest(unittest.TestCase):
    def test_rising_shed_tie_means_warp_on_top(self):
        d = ops.new_draft(ends=4, picks=1)
        self.assertEqual(d.tieup[0], (1, 2))
        self.assertEqual(ops.drawdown(d), [[True, True, False, False]])

    def test_twill_steps_one_end_per_pick(self):
        self.assertEqual(
            ops.drawdown(ops.new_draft(ends=4, picks=4)),
            [
                [True, True, False, False],
                [False, True, True, False],
                [False, False, True, True],
                [True, False, False, True],
            ],
        )

    def test_empty_end_or_pick_is_blank(self):
        d = ops.set_end(ops.new_draft(ends=2, picks=2), 1, None)
        d = ops.set_pick(d, 2, None)
        self.assertEqual(ops.drawdown(d), [[None, True], [None, None]])


class EditTest(unittest.TestCase):
    def test_edits_do_not_change_the_original(self):
        d = ops.new_draft()
        ops.set_end(d, 1, 4)
        self.assertEqual(d.threading[0], 1)

    def test_tie_and_untie(self):
        d = ops.set_tieup(ops.new_draft(), treadle=1, shaft=4, raised=True)
        self.assertEqual(d.tieup[0], (1, 2, 4))
        d = ops.set_tieup(d, treadle=1, shaft=1, raised=False)
        self.assertEqual(d.tieup[0], (2, 4))

    def test_invalid_values_are_rejected(self):
        d = ops.new_draft()
        for call in (
            lambda: ops.set_end(d, 0, 1),
            lambda: ops.set_end(d, 1, 5),
            lambda: ops.set_end(d, True, 1),
            lambda: ops.set_pick(d, 1, 5),
            lambda: ops.set_tieup(d, 1, 1, "yes"),
            lambda: ops.set_color(d, "threading", 1, 1, "red"),
            lambda: ops.set_color(d, [], 1, 1, RED),
            lambda: ops.reverse(d, "threading", 3, 2),
            lambda: ops.resize(d, shafts=9),
            lambda: ops.resize(d, treadles=11),
            lambda: ops.repeat(d, "threading", 1, 32, copies=80),
            lambda: ops.mirror(d, "threading", 2, 2, double_turn=False),
        ):
            with self.assertRaises(ops.DraftError):
                call()

    def test_eight_shafts_and_ten_treadles(self):
        d = ops.new_draft(shafts=8, treadles=10)
        self.assertEqual(d.threading[:9], (1, 2, 3, 4, 5, 6, 7, 8, 1))
        self.assertEqual(len(d.tieup), 10)

    def test_resize_empties_references_to_removed_shafts_and_treadles(self):
        d = ops.resize(ops.new_draft(ends=4, picks=4), shafts=2, treadles=2)
        self.assertEqual(d.threading, (1, 2, None, None))
        self.assertEqual(d.treadling, (1, 2, None, None))
        self.assertEqual(d.tieup, ((1, 2), (2,)))

    def test_resize_extends_with_empty_threads_in_the_last_color(self):
        d = ops.resize(colored_run("threading"), ends=6)
        self.assertEqual(d.threading, (1, 2, 3, 4, None, None))
        self.assertEqual(d.warp_colors[3:], (BLACK,) * 3)


class RunOperationTest(unittest.TestCase):
    def assert_run(self, operation, pattern, colors, **params):
        for axis in ("threading", "treadling"):
            with self.subTest(axis=axis):
                pattern_field, color_field, _ = ops.AXES[axis]
                d = operation(colored_run(axis), axis, **params)
                self.assertEqual(getattr(d, pattern_field), pattern)
                self.assertEqual(getattr(d, color_field), colors)

    def test_repeat_inserts_after_the_run(self):
        self.assert_run(
            ops.repeat,
            (1, 2, 1, 2, 1, 2, 3, 4),
            (RED, BLUE, RED, BLUE, RED, BLUE, GREEN, BLACK),
            first=1, last=2, copies=2,
        )

    def test_point_mirror(self):
        self.assert_run(
            ops.mirror,
            (1, 2, 3, 4, 3, 2, 1),
            (RED, BLUE, GREEN, BLACK, GREEN, BLUE, RED),
            first=1, last=4, double_turn=False,
        )

    def test_double_turn_mirror(self):
        self.assert_run(
            ops.mirror,
            (1, 2, 3, 4, 4, 3, 2, 1),
            (RED, BLUE, GREEN, BLACK, BLACK, GREEN, BLUE, RED),
            first=1, last=4, double_turn=True,
        )

    def test_reverse_part_of_a_draft(self):
        self.assert_run(
            ops.reverse,
            (1, 3, 2, 4),
            (RED, GREEN, BLUE, BLACK),
            first=2, last=3,
        )


    def test_insert_adds_empty_threads_at_either_side_of_a_run(self):
        self.assert_run(
            ops.insert,
            (1, None, None, 2, 3, 4),
            (RED, "#abcdef", "#abcdef", BLUE, GREEN, BLACK),
            at=2, color="#ABCDEF", count=2,
        )
        self.assert_run(
            ops.insert,
            (1, 2, 3, 4, None),
            (RED, BLUE, GREEN, BLACK, RED),
            at=5, color=RED,
        )

    def test_delete_renumbers_but_keeps_one_thread(self):
        self.assert_run(ops.delete, (1, 4), (RED, BLACK), first=2, last=3)
        d = ops.new_draft()
        for call in (
            lambda: ops.delete(d, "threading", 1, 32),
            lambda: ops.insert(d, "threading", 34, RED),
            lambda: ops.insert(d, "threading", 1, RED, count=ops.MAX_THREADS),
        ):
            with self.assertRaises(ops.DraftError):
                call()


class SessionTest(unittest.TestCase):
    def test_redo_restores_undone_changes_until_a_new_edit(self):
        session = DraftSession()
        session.apply("set_end", {"end": 1, "shaft": 3})
        first_edit = session.draft
        session.apply("set_end", {"end": 1, "shaft": 4})
        second_edit = session.draft
        session.undo()
        session.undo()
        self.assertEqual(session.redo(), first_edit)
        self.assertEqual(session.redo(), second_edit)
        self.assertEqual(session.redo(), second_edit)
        session.undo()
        session.apply("set_end", {"end": 1, "shaft": 2})
        self.assertFalse(session.state()["can_redo"])

    def test_undo_steps_back_one_change_at_a_time(self):
        session = DraftSession()
        original = session.draft
        session.apply("set_end", {"end": 1, "shaft": 3})
        first_edit = session.draft
        session.apply("reverse", {"axis": "threading", "first": 1, "last": 4})
        self.assertEqual(session.undo(), first_edit)
        self.assertEqual(session.undo(), original)
        self.assertEqual(session.undo(), original)
        self.assertFalse(session.state()["can_undo"])

    def test_no_op_and_failed_operations_add_no_undo_step(self):
        session = DraftSession()
        session.apply("set_end", {"end": 1, "shaft": 1})
        for name, params in (("nope", {}), ("set_end", {"bogus": 1}), ("set_end", {})):
            with self.assertRaises(ops.DraftError):
                session.apply(name, params)
        self.assertFalse(session.state()["can_undo"])

    def test_new_draft_can_be_undone(self):
        session = DraftSession()
        session.apply("set_end", {"end": 1, "shaft": 3})
        edited = session.draft
        session.apply("new")
        self.assertEqual(session.undo(), edited)


if __name__ == "__main__":
    unittest.main()
