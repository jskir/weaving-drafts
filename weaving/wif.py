"""Read and write WIF 1.1 (Weaving Information File) drafts.

WIF numbers map directly onto ours: warp thread 1 is end 1, weft thread 1 is
pick 1 and shaft 1 is shaft 1. Sinking-shed tie-ups are kept as written.
"""

from weaving import draft as ops

# Sections that are read, or (LIFTPLAN) redundant alongside a treadling.
_USED_SECTIONS = {
    "WIF", "CONTENTS", "WEAVING", "WARP", "WEFT", "COLOR PALETTE", "COLOR TABLE",
    "THREADING", "TIEUP", "TREADLING", "LIFTPLAN", "WARP COLORS", "WEFT COLORS",
}


def to_wif(draft):
    """The draft as the text of a WIF file."""
    palette = list(dict.fromkeys(draft.warp_colors + draft.weft_colors))
    index = {color: n for n, color in enumerate(palette, start=1)}
    sections = {
        "WIF": {
            "Version": "1.1",
            "Date": "April 20, 1997",
            "Developers": "wif@mhsoft.com",
            "Source Program": "weaving-drafts",
        },
        "CONTENTS": dict.fromkeys(
            (
                "COLOR PALETTE", "WEAVING", "WARP", "WEFT", "COLOR TABLE",
                "THREADING", "TIEUP", "TREADLING", "WARP COLORS", "WEFT COLORS",
            ),
            "true",
        ),
        "COLOR PALETTE": {"Entries": len(palette), "Form": "RGB", "Range": "0,255"},
        "WEAVING": {
            "Shafts": draft.shafts,
            "Treadles": draft.treadles,
            "Rising Shed": "true",
        },
        "WARP": {"Threads": len(draft.threading), "Color": index[draft.warp_colors[0]]},
        "WEFT": {"Threads": len(draft.treadling), "Color": index[draft.weft_colors[0]]},
        "COLOR TABLE": {
            n: ",".join(str(int(color[i : i + 2], 16)) for i in (1, 3, 5))
            for color, n in index.items()
        },
        "THREADING": _numbered(draft.threading),
        "TIEUP": {
            n: ",".join(map(str, shafts)) for n, shafts in enumerate(draft.tieup, start=1)
        },
        "TREADLING": _numbered(draft.treadling),
        "WARP COLORS": {n: index[c] for n, c in enumerate(draft.warp_colors, start=1)},
        "WEFT COLORS": {n: index[c] for n, c in enumerate(draft.weft_colors, start=1)},
    }
    lines = []
    for name, entries in sections.items():
        lines.append(f"[{name}]")
        lines.extend(f"{key}={value}" for key, value in entries.items())
        lines.append("")
    return "\r\n".join(lines)


def from_wif(text):
    """Return (draft, notes). Notes say what was changed or left out.

    Raises DraftError for files this app cannot represent faithfully.
    """
    sections = _parse(text)
    if "WIF" not in sections:
        raise ops.DraftError("this is not a WIF file")
    notes = []

    threading = _choices(sections, "THREADING", "end {} is on more than one shaft")
    treadling = _choices(sections, "TREADLING", "pick {} uses more than one treadle")
    if not treadling and sections.get("LIFTPLAN"):
        raise ops.DraftError("this file has a liftplan and no treadling")
    tieup = {
        _number(key): tuple(sorted(set(_numbers(value))))
        for key, value in sections.get("TIEUP", {}).items()
    }

    weaving = sections.get("WEAVING", {})
    shafts = _loom_size(
        "shafts", weaving, ops.MIN_SHAFTS, ops.MAX_SHAFTS,
        [*threading.values(), *(s for tied in tieup.values() for s in tied)],
    )
    treadles = _loom_size(
        "treadles", weaving, ops.MIN_TREADLES, ops.MAX_TREADLES,
        [*treadling.values(), *(t for t, tied in tieup.items() if tied)],
    )
    if weaving.get("rising shed", "true").lower() in ("false", "no", "off", "0"):
        notes.append(
            "This file is for a sinking-shed loom. The tie-up marks were kept as "
            "written; on your loom each mark raises that shaft."
        )

    ends = _thread_count(sections, "WARP", threading, "end")
    picks = _thread_count(sections, "WEFT", treadling, "pick")
    colors = _color_table(sections)
    draft = ops.Draft(
        shafts=shafts,
        treadles=treadles,
        threading=tuple(threading.get(n) for n in range(1, ends + 1)),
        warp_colors=_thread_colors(sections, "WARP", ends, colors, ops.DEFAULT_WARP, notes),
        treadling=tuple(treadling.get(n) for n in range(1, picks + 1)),
        weft_colors=_thread_colors(sections, "WEFT", picks, colors, ops.DEFAULT_WEFT, notes),
        tieup=tuple(tieup.get(n, ()) for n in range(1, treadles + 1)),
    )

    dropped = [name for name in sections if name not in _USED_SECTIONS]
    if dropped:
        notes.append(f"Not kept if you save: {', '.join(dropped).lower()}.")
    return draft, notes


def _numbered(values):
    return {n: value for n, value in enumerate(values, start=1) if value is not None}


def _parse(text):
    sections = {}
    current = None
    for line in text.lstrip("\ufeff").splitlines():
        line = line.strip()
        if not line or line.startswith(";"):
            continue
        if line.startswith("[") and line.endswith("]"):
            current = sections.setdefault(line[1:-1].strip().upper(), {})
        elif current is not None and "=" in line:
            key, value = line.split("=", 1)
            current[key.strip().lower()] = value.split(";")[0].strip()
    return sections


def _number(text):
    try:
        number = int(text)
    except ValueError:
        raise ops.DraftError(f"expected a number in the file, found {text!r}") from None
    if number < 0:
        raise ops.DraftError(f"the file has a negative number: {number}")
    return number


def _numbers(value):
    """A comma-separated list; blanks and zeros mean nothing is selected."""
    numbers = [_number(part) for part in value.split(",") if part.strip()]
    return [n for n in numbers if n]


def _choices(sections, name, problem):
    chosen = {}
    for key, value in sections.get(name, {}).items():
        thread = _number(key)
        numbers = set(_numbers(value))
        if len(numbers) > 1:
            raise ops.DraftError(problem.format(thread))
        if numbers:
            chosen[thread] = numbers.pop()
    return chosen


def _loom_size(name, weaving, low, high, used):
    highest = max(used, default=0)
    if highest > high:
        raise ops.DraftError(f"this draft uses {highest} {name}; the limit is {high}")
    return min(high, max(low, highest, _number(weaving.get(name, "0"))))


def _thread_count(sections, name, chosen, thread):
    declared = _number(sections.get(name, {}).get("threads", "0"))
    count = max(declared, max(chosen, default=0))
    if not 1 <= count <= ops.MAX_THREADS:
        raise ops.DraftError(
            f"this draft has {count} {thread}s; it must have 1 to {ops.MAX_THREADS}"
        )
    return count


def _color_table(sections):
    bounds = _numbers_keeping_zero(
        sections.get("COLOR PALETTE", {}).get("range", "0,255"), 2
    )
    low, high = bounds
    if high <= low:
        raise ops.DraftError("the file's color range is invalid")
    colors = {}
    for key, value in sections.get("COLOR TABLE", {}).items():
        parts = _numbers_keeping_zero(value, 3)
        if not all(low <= part <= high for part in parts):
            raise ops.DraftError(f"color {key} is outside the file's color range")
        colors[_number(key)] = "#" + "".join(
            f"{round((part - low) * 255 / (high - low)):02x}" for part in parts
        )
    return colors


def _numbers_keeping_zero(value, count):
    parts = [_number(part) for part in value.split(",")]
    if len(parts) != count:
        raise ops.DraftError(f"expected {count} numbers in the file, found {value!r}")
    return parts


def _thread_colors(sections, name, count, colors, default, notes):
    fallback = sections.get(name, {}).get("color", "").split(",")[0]
    each = sections.get(f"{name} COLORS", {})
    result = []
    missing = False
    for thread in range(1, count + 1):
        index = each.get(str(thread), fallback)
        color = colors.get(_number(index)) if index else None
        missing = missing or color is None
        result.append(color or default)
    if missing:
        notes.append(f"Some {name.lower()} colors were not in the file; defaults were used.")
    return tuple(result)
