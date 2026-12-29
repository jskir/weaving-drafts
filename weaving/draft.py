"""Draft model and operations for a rising-shed jack loom.

No UI or web code belongs here. All numbering is 1-based:

* end 1 is the rightmost warp end;
* pick 1 is the first pick, at the top of the drawdown;
* shaft 1 is the bottom row of the threading and tie-up;
* treadle 1 is nearest the drawdown;
* a tie-up mark means the treadle raises that shaft.

Every operation returns a new Draft and leaves the original unchanged.
"""

import re
from dataclasses import asdict, dataclass, replace

MIN_SHAFTS, MAX_SHAFTS = 2, 8
MIN_TREADLES, MAX_TREADLES = 2, 10
MAX_THREADS = 2400
DEFAULT_WARP = "#1f4e79"
DEFAULT_WEFT = "#f2e8cf"

# axis -> (pattern field, color field, name of one thread)
AXES = {
    "threading": ("threading", "warp_colors", "end"),
    "treadling": ("treadling", "weft_colors", "pick"),
}


class DraftError(ValueError):
    """An operation was asked to do something the draft cannot do."""


@dataclass(frozen=True)
class Draft:
    shafts: int
    treadles: int
    threading: tuple  # shaft number or None, one per end
    warp_colors: tuple
    treadling: tuple  # treadle number or None, one per pick
    weft_colors: tuple
    tieup: tuple  # for each treadle, a sorted tuple of the shafts it raises

    def to_dict(self):
        return asdict(self)


def new_draft(shafts=4, treadles=4, ends=32, picks=32):
    """A straight draw, straight treadling, with a balanced twill tie-up."""
    _check_int("shafts", shafts, MIN_SHAFTS, MAX_SHAFTS)
    _check_int("treadles", treadles, MIN_TREADLES, MAX_TREADLES)
    _check_int("ends", ends, 1, MAX_THREADS)
    _check_int("picks", picks, 1, MAX_THREADS)
    half = max(1, shafts // 2)
    tieup = tuple(
        tuple(sorted((t + k) % shafts + 1 for k in range(half)))
        for t in range(treadles)
    )
    return Draft(
        shafts=shafts,
        treadles=treadles,
        threading=tuple(i % shafts + 1 for i in range(ends)),
        warp_colors=(DEFAULT_WARP,) * ends,
        treadling=tuple(i % treadles + 1 for i in range(picks)),
        weft_colors=(DEFAULT_WEFT,) * picks,
        tieup=tieup,
    )


def drawdown(draft):
    """Return rows[pick][end]: True = warp on top, False = weft on top.

    A cell is None when its end is unthreaded or its pick has no treadle.
    """
    rows = treadle_rows(draft)
    blank = [None] * len(draft.threading)
    return [list(blank if t is None else rows[t - 1]) for t in draft.treadling]


def treadle_rows(draft):
    """The drawdown row each treadle produces: much smaller than a large drawdown."""
    return [
        [None if shaft is None else shaft in tied for shaft in draft.threading]
        for tied in map(frozenset, draft.tieup)
    ]


def set_end(draft, end, shaft):
    """Thread one warp end on a shaft, or pass shaft=None to leave it empty."""
    _check_int("end", end, 1, len(draft.threading))
    if shaft is not None:
        _check_int("shaft", shaft, 1, draft.shafts)
    return replace(draft, threading=_put(draft.threading, end - 1, shaft))


def set_pick(draft, pick, treadle):
    """Choose the treadle for one pick, or pass treadle=None to leave it empty."""
    _check_int("pick", pick, 1, len(draft.treadling))
    if treadle is not None:
        _check_int("treadle", treadle, 1, draft.treadles)
    return replace(draft, treadling=_put(draft.treadling, pick - 1, treadle))


def set_tieup(draft, treadle, shaft, raised):
    """Tie (raised=True) or untie (raised=False) a shaft on a treadle."""
    _check_int("treadle", treadle, 1, draft.treadles)
    _check_int("shaft", shaft, 1, draft.shafts)
    _check_bool("raised", raised)
    shafts = set(draft.tieup[treadle - 1])
    if raised:
        shafts.add(shaft)
    else:
        shafts.discard(shaft)
    return replace(draft, tieup=_put(draft.tieup, treadle - 1, tuple(sorted(shafts))))


def set_color(draft, axis, first, last, color):
    """Color a run of warp ends (axis="threading") or weft picks ("treadling")."""
    _, color_field, _ = _axis(axis)
    colors = getattr(draft, color_field)
    _check_run(draft, axis, first, last)
    _check_color(color)
    painted = (color.lower(),) * (last - first + 1)
    return replace(draft, **{color_field: colors[: first - 1] + painted + colors[last:]})


def insert(draft, axis, at, color, count=1):
    """Add empty threads of one color so that the first of them is number `at`.

    Use at = length + 1 to add them after the last thread.
    """
    pattern_field, color_field, thread = _axis(axis)
    pattern = getattr(draft, pattern_field)
    colors = getattr(draft, color_field)
    _check_int(f"new {thread} number", at, 1, len(pattern) + 1)
    _check_int("count", count, 1, MAX_THREADS)
    _check_color(color)
    if len(pattern) + count > MAX_THREADS:
        raise DraftError(f"a draft can have at most {MAX_THREADS} {thread}s")
    return replace(draft, **{
        pattern_field: pattern[: at - 1] + (None,) * count + pattern[at - 1 :],
        color_field: colors[: at - 1] + (color.lower(),) * count + colors[at - 1 :],
    })


def delete(draft, axis, first, last):
    """Remove a run; later threads are renumbered. At least one thread must remain."""
    _check_run(draft, axis, first, last)
    pattern_field, color_field, thread = _axis(axis)
    if last - first + 1 == len(getattr(draft, pattern_field)):
        raise DraftError(f"a draft needs at least one {thread}")
    changes = {}
    for field in (pattern_field, color_field):
        values = getattr(draft, field)
        changes[field] = values[: first - 1] + values[last:]
    return replace(draft, **changes)


def repeat(draft, axis, first, last, copies=1):
    """Insert extra copies of a run directly after it. Colors travel with threads."""
    _check_run(draft, axis, first, last)
    _check_int("copies", copies, 1, MAX_THREADS)
    return _insert_after(draft, axis, first, last, lambda run: run * copies)


def mirror(draft, axis, first, last, double_turn):
    """Insert the reflection of a run directly after it. Colors travel with threads.

    double_turn=False is point style: 1-2-3-4 becomes 1-2-3-4-3-2-1.
    double_turn=True is a full reflection: 1-2-3-4 becomes 1-2-3-4-4-3-2-1.
    """
    _check_run(draft, axis, first, last)
    _check_bool("double_turn", double_turn)
    if not double_turn and first == last:
        raise DraftError("point-style mirroring needs a run of at least two threads")
    skip = 0 if double_turn else 1
    return _insert_after(draft, axis, first, last, lambda run: run[::-1][skip:])


def reverse(draft, axis, first, last):
    """Reverse the order of a run in place. Colors travel with threads."""
    _check_run(draft, axis, first, last)
    changes = {}
    for field in _axis(axis)[:2]:
        values = getattr(draft, field)
        run = values[first - 1 : last]
        changes[field] = values[: first - 1] + run[::-1] + values[last:]
    return replace(draft, **changes)


def resize(draft, ends=None, picks=None, shafts=None, treadles=None):
    """Change the draft size. Omitted values stay as they are.

    New ends and picks are empty and take the color of the previous last thread.
    Removing shafts or treadles empties whatever referred to them.
    """
    ends = len(draft.threading) if ends is None else ends
    picks = len(draft.treadling) if picks is None else picks
    shafts = draft.shafts if shafts is None else shafts
    treadles = draft.treadles if treadles is None else treadles
    _check_int("ends", ends, 1, MAX_THREADS)
    _check_int("picks", picks, 1, MAX_THREADS)
    _check_int("shafts", shafts, MIN_SHAFTS, MAX_SHAFTS)
    _check_int("treadles", treadles, MIN_TREADLES, MAX_TREADLES)

    threading = tuple(
        s if s is None or s <= shafts else None for s in draft.threading
    )
    treadling = tuple(
        t if t is None or t <= treadles else None for t in draft.treadling
    )
    tieup = tuple(tuple(s for s in tied if s <= shafts) for tied in draft.tieup)
    return Draft(
        shafts=shafts,
        treadles=treadles,
        threading=_fit(threading, ends, None),
        warp_colors=_fit(draft.warp_colors, ends, draft.warp_colors[-1]),
        treadling=_fit(treadling, picks, None),
        weft_colors=_fit(draft.weft_colors, picks, draft.weft_colors[-1]),
        tieup=_fit(tieup, treadles, ()),
    )


def _axis(axis):
    if not isinstance(axis, str) or axis not in AXES:
        raise DraftError('axis must be "threading" or "treadling"')
    return AXES[axis]


def _check_int(name, value, low, high):
    if type(value) is not int or not low <= value <= high:
        raise DraftError(f"{name} must be a whole number from {low} to {high}")


def _check_bool(name, value):
    if type(value) is not bool:
        raise DraftError(f"{name} must be true or false")


def _check_color(color):
    if not isinstance(color, str) or not re.fullmatch(r"#[0-9a-fA-F]{6}", color):
        raise DraftError("color must look like #1f4e79")


def _check_run(draft, axis, first, last):
    pattern_field, _, thread = _axis(axis)
    length = len(getattr(draft, pattern_field))
    _check_int(f"first {thread}", first, 1, length)
    _check_int(f"last {thread}", last, first, length)


def _insert_after(draft, axis, first, last, make_addition):
    pattern_field, color_field, thread = _axis(axis)
    changes = {}
    for field in (pattern_field, color_field):
        values = getattr(draft, field)
        addition = make_addition(values[first - 1 : last])
        if len(values) + len(addition) > MAX_THREADS:
            raise DraftError(f"a draft can have at most {MAX_THREADS} {thread}s")
        changes[field] = values[:last] + addition + values[last:]
    return replace(draft, **changes)


def _put(values, index, value):
    return values[:index] + (value,) + values[index + 1 :]


def _fit(values, length, filler):
    return values[:length] + (filler,) * (length - len(values))
