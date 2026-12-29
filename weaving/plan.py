"""Project planning: finished size, warp length, yarn amounts and sleying.

No UI or web code belongs here. Sizes are as woven on the loom. Percentages are added
to (draw-in, take-up) or removed from (shrinkage) the woven size:

* width in reed = woven width x (1 + draw-in)
* warp length for woven cloth = woven length x (1 + take-up)
* washed size = woven size x (1 - shrinkage)

Imperial: inches, ends and picks per inch, dents per inch, yards.
Metric: centimeters, ends and picks per cm, dents per 10 cm, meters.
"""

import math
from collections import Counter
from fractions import Fraction

from weaving.draft import DraftError

DEFAULTS = {
    "units": "imperial",
    "sett": 20,  # ends per inch or cm, in the reed
    "ppi": 20,  # picks per inch or cm
    "reed": 10,  # dents per inch, or per 10 cm
    "width_from": "draft",  # or "size"
    "width_repeats": 1,
    "width": 20,
    "length_from": "draft",
    "length_repeats": 1,
    "length": 70,
    "drawin": 10,
    "takeup": 10,
    "width_shrinkage": 10,
    "length_shrinkage": 10,
    "items": 1,
    "finish": "hem",  # or "fringe"
    "hem": 1.5,  # woven, at each end of each item
    "fringe": 6,  # unwoven warp, at each end of each item
    "hem_weft": "body",  # or "separate"
    "hem_ppi": 24,
    "cut_picks": 3,  # between items
    "floating": True,  # one extra end each side
    "loom_back": 13,
    "loom_front": 10,
    "sampling": False,
    "sample_length": 18,
    "warp_cone": 0,  # yards or meters per cone; 0 = do not count cones
    "weft_cone": 0,
    "hem_cone": 0,
}

# Defaults that are lengths or rates, for converting to metric.
_PER_METRIC = {
    "sett": 1 / 2.54, "ppi": 1 / 2.54, "hem_ppi": 1 / 2.54, "reed": 10 / 2.54,
    **dict.fromkeys(
        ("width", "length", "hem", "fringe", "loom_back", "loom_front", "sample_length"), 2.54),
}

_CHOICES = {
    "units": ("imperial", "metric"),
    "width_from": ("draft", "size"),
    "length_from": ("draft", "size"),
    "finish": ("hem", "fringe"),
    "hem_weft": ("body", "separate"),
}
_WHOLE = {"width_repeats": (1, 1000), "length_repeats": (1, 1000),
          "items": (1, 100), "cut_picks": (0, 100)}
_POSITIVE = ("sett", "ppi", "reed", "width", "length", "hem_ppi")
MAX_VALUE = 100_000


def plan(draft, params=None):
    """Work out a project from a draft. Omitted settings take their DEFAULTS."""
    p = _settings(params or {})
    metric = p["units"] == "metric"
    per_long = 100 if metric else 36  # cm in a meter, inches in a yard
    sett, ppi = p["sett"], p["ppi"]
    drawin = 1 + p["drawin"] / 100
    takeup = 1 + p["takeup"] / 100

    if p["width_from"] == "draft":
        ends = len(draft.threading) * p["width_repeats"]
        reed_width = ends / sett
        width = reed_width / drawin
    else:
        width = p["width"]
        reed_width = width * drawin
        ends = round(reed_width * sett)
    if p["length_from"] == "draft":
        picks = len(draft.treadling) * p["length_repeats"]
        length = picks / ppi
    else:
        length = p["length"]
        picks = round(length * ppi)
    if not 1 <= ends <= MAX_VALUE or not 1 <= picks <= MAX_VALUE:
        raise DraftError("that size works out to no threads, or far too many")

    items = p["items"]
    hemmed = p["finish"] == "hem"
    hem = p["hem"] if hemmed else 0
    fringe = 0 if hemmed else p["fringe"]
    cut_lines = items - 1
    sample = p["sample_length"] if p["sampling"] else 0
    warp_length = (
        items * ((length + 2 * hem) * takeup + 2 * fringe)
        + cut_lines * p["cut_picks"] / ppi * takeup
        + p["loom_back"] + p["loom_front"] + sample
    )

    warp_ends = _cycle(draft.warp_colors, ends)
    total_ends = ends
    if p["floating"]:
        warp_ends[draft.warp_colors[0]] += 1
        warp_ends[_nth(draft.warp_colors, ends - 1)] += 1
        total_ends += 2
    warp = [
        _yarn(color, count * warp_length / per_long, p["warp_cone"], ends=count)
        for color, count in warp_ends.most_common()
    ]

    separate = p["hem_weft"] == "separate"
    hem_picks = round(2 * hem * (p["hem_ppi"] if separate else ppi)) * items
    body = _cycle(draft.weft_colors, picks)
    # Hems in the body yarn are shared among its colors in the same proportions.
    share = 1 if separate else 1 + hem_picks / (picks * items)
    pick_length = reed_width / per_long
    weft = [
        _yarn(color, count * items * share * pick_length, p["weft_cone"])
        for color, count in body.most_common()
    ]
    hem_yarn = None
    if separate and hem_picks:
        hem_yarn = _yarn(None, hem_picks * pick_length, p["hem_cone"])
    cut_yarn = cut_lines * p["cut_picks"] * pick_length

    notes = []
    if None in draft.threading:
        notes.append("Some ends in the draft are not threaded; they are still counted.")
    if None in draft.treadling:
        notes.append("Some picks have no treadle; they are still counted.")
    for name, size, dimension in (
        ("end", ends, len(draft.threading)), ("pick", picks, len(draft.treadling))
    ):
        repeats, extra = divmod(size, dimension)
        if extra:
            notes.append(f"{size} {name}s is {repeats} draft repeats plus {extra} {name}s.")

    return {
        "units": p["units"],
        "ends": ends,
        "total_ends": total_ends,
        "picks": picks,
        "reed_width": reed_width,
        "woven": [width, length],
        "washed": [
            width * (1 - p["width_shrinkage"] / 100),
            length * (1 - p["length_shrinkage"] / 100),
        ],
        "warp_length": warp_length / per_long,
        "warp": warp,
        "warp_total": total_ends * warp_length / per_long,
        "weft": weft,
        "hem_yarn": hem_yarn,
        "cut_yarn": cut_yarn,
        "weft_total": sum(y["amount"] for y in weft),
        "sleying": _sleying(sett * 10 / p["reed"] if metric else sett / p["reed"], total_ends),
        "notes": notes,
    }


def _settings(params):
    unknown = set(params) - set(DEFAULTS)
    if unknown:
        raise DraftError(f"unknown planning setting: {', '.join(sorted(unknown))}")
    units = params.get("units", DEFAULTS["units"])
    p = dict(DEFAULTS)
    if units == "metric":
        for name, factor in _PER_METRIC.items():
            p[name] *= factor
    p.update(params)
    for name, value in p.items():
        label = name.replace("_", " ")
        if name in _CHOICES:
            if value not in _CHOICES[name]:
                raise DraftError(f"{label} must be one of {', '.join(_CHOICES[name])}")
        elif isinstance(DEFAULTS[name], bool):
            if type(value) is not bool:
                raise DraftError(f"{label} must be true or false")
        elif name in _WHOLE:
            low, high = _WHOLE[name]
            if type(value) is not int or not low <= value <= high:
                raise DraftError(f"{label} must be a whole number from {low} to {high}")
        else:
            positive = name in _POSITIVE
            if (type(value) not in (int, float) or not 0 <= value <= MAX_VALUE
                    or (positive and value < 0.1)):
                raise DraftError(f"{label} must be a number {'above' if positive else 'from'} 0")
    for name in ("width_shrinkage", "length_shrinkage"):
        if p[name] >= 100:
            raise DraftError("shrinkage must be under 100%")
    return p


def _nth(colors, index):
    return colors[index % len(colors)]


def _cycle(colors, count):
    """How many threads of each color when the draft's colors repeat for `count` threads."""
    repeats, extra = divmod(count, len(colors))
    totals = Counter()
    for color, n in Counter(colors).items():
        totals[color] = n * repeats
    totals.update(colors[:extra])
    return +totals  # drop colors that did not get any threads


def _yarn(color, amount, cone, **extra):
    cones = math.ceil(amount / cone) if cone else None
    return {"color": color, "amount": amount, "cones": cones, **extra}


def _sleying(per_dent, ends):
    """The repeating number of ends to put through successive dents."""
    ratio = Fraction(per_dent).limit_denominator(12)
    if ratio <= 0:
        return None
    pattern = [
        math.floor((i + 1) * ratio) - math.floor(i * ratio)
        for i in range(ratio.denominator)
    ]
    return {
        "pattern": pattern,
        "dents": math.ceil(ends / ratio),
        "exact": abs(float(ratio) - per_dent) < 1e-3,
    }
