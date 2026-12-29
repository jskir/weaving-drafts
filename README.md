# Weaving drafts

A local draft editor for a rising-shed jack loom with 2–8 shafts and 2–10 treadles.

Run from the repository root (PowerShell), then open http://127.0.0.1:8100:

    python -m venv .venv
    .venv\Scripts\python -m pip install -r requirements.txt
    .venv\Scripts\python -m weaving

Tests:

    .venv\Scripts\python -m unittest discover -s tests -t .

The draft lives in memory: reloading the page keeps it, stopping the server discards it.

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
- `session.py`: `DraftSession.apply(name, params)` and `undo()`.
- `web.py`, `static/`: HTTP layer and browser UI.

A chat assistant should call `apply`, `undo` and `state` on a `DraftSession`. To let it
edit what is on screen, pass that same session to `create_app(session)`. The page does not
yet refresh by itself after changes made outside it.
