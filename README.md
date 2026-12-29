# Weaving drafts

A local draft editor for a rising-shed jack loom with 2–8 shafts, 2–10 treadles and up
to 2,400 ends and 2,400 picks.

Run from the repository root (PowerShell), then open http://127.0.0.1:8100:

    python -m venv .venv
    .venv\Scripts\python -m pip install -r requirements.txt
    .venv\Scripts\python -m weaving

Tests:

    .venv\Scripts\python -m unittest discover -s tests -t .

The draft lives in memory: reloading the page keeps it, stopping the server discards it.
Use **Save WIF** to keep it (your browser downloads the file) and **Open WIF** to load one.

The **Zoom** menu can fit the whole draft on screen. Below 44% it is view only, and
colors blend. Cells are square unless you turn on true proportions under Project planning.

While you scroll, the threading stays at the top and the treadling at the right, with the
tie-up in the corner (unless the window is too small to leave room for the drawdown).

## Editing a run

Click an end or pick number, then Shift-click another, to select a run.

- **Insert before / after** adds unthreaded ends, or picks with no treadle, in the current
  thread color. "Before" means the lower numbers: right of an end, above a pick.
- **Delete run** removes the run and renumbers the rest.
- **Undo** (Ctrl+Z) and **Redo** (Ctrl+Y or Ctrl+Shift+Z) keep up to 200 steps.

## Project planning

Open **Project planning** to get the size, warp length, yarn amounts and sleying. It reads
the draft and its colors without changing them. Width and length can each come from the
draft (repeated as often as you like) or from a size, with the draft's colors repeating to
fill it. The browser remembers your settings.

- Sizes are as woven on the loom; the washed size is shrinkage taken off that.
- Width in reed is the woven width plus draw-in. Woven warp length gets take-up added.
- Warp: every item with its hems or fringe, the cut lines between items, loom waste
  (13 in at the back and 10 in at the front to start) and, if chosen, a sample.
- Floating selvedges are two ends beyond the draft, in the outside ends' colors.
- Each pick uses the width in reed. A sample adds warp only.
- Yarn amounts have no spare beyond these allowances.
- True proportions use the ends per inch after draw-in and the picks per inch.

## WIF files

- Thread, pick, shaft and treadle numbers are used as written.
- Sinking-shed tie-ups are kept as written, with a notice.
- Files needing more than 8 shafts, 10 treadles or 2,400 threads, a liftplan without
  treadling, or several shafts per end or treadles per pick are refused.
- Only the draft and thread colors are kept. Thickness, spacing, notes and the like are
  not written back when you save.

## Conventions

- Threading on top, tie-up top right, treadling down the right side.
- End 1 is at the right. Shaft 1 is the bottom row. Treadle 1 is nearest the drawdown.
- Pick 1 is at the top; the drawdown reads downward.
- A tie-up mark means the treadle raises that shaft. One treadle per pick.
- The drawdown shows warp color where the end is raised, weft color otherwise.
- Repeat and mirror insert new threads directly after the selected run; reverse works in place.
- Mirror is offered both point style (1-2-3-4-3-2-1) and double turn (1-2-3-4-4-3-2-1).
- Thread colors travel with ends and picks.

## Layout

- `draft.py`: the draft and its operations, no web code.
- `wif.py`: reading and writing WIF files.
- `plan.py`: project planning arithmetic.
- `session.py`: `DraftSession.apply(name, params)`, `undo()`, `redo()`, `open_wif()` and
  `save_wif()`.
- `web.py`, `static/`: HTTP layer and browser UI.

A chat assistant should call `apply`, `undo` and `state` on a `DraftSession`. To let it
edit what is on screen, pass that same session to `create_app(session)`. The page does not
yet refresh by itself after changes made outside it.
