"""An editable draft with undo: the single entry point for the UI and, later, chat.

Call ``apply(name, params)`` with a name from OPERATIONS.
"""

import inspect
import threading

from weaving import draft as ops
from weaving import wif


def _new(draft, shafts=4, treadles=4, ends=32, picks=32):
    return ops.new_draft(shafts, treadles, ends, picks)


OPERATIONS = {
    "set_end": ops.set_end,
    "set_pick": ops.set_pick,
    "set_tieup": ops.set_tieup,
    "set_color": ops.set_color,
    "repeat": ops.repeat,
    "mirror": ops.mirror,
    "reverse": ops.reverse,
    "resize": ops.resize,
    "new": _new,
}

HISTORY_LIMIT = 200


class DraftSession:
    def __init__(self, draft=None):
        self.draft = draft or ops.new_draft()
        self._history = []
        self._lock = threading.RLock()

    def apply(self, name, params=None):
        operation = OPERATIONS.get(name)
        if operation is None:
            raise ops.DraftError(f"unknown operation: {name}")
        params = params or {}
        try:
            inspect.signature(operation).bind(None, **params)
        except TypeError as error:
            raise ops.DraftError(f"{name}: {error}") from None
        with self._lock:
            return self._commit(operation(self.draft, **params))

    def open_wif(self, text):
        """Replace the draft with a WIF file's contents. Returns notes for the user."""
        result, notes = wif.from_wif(text)
        with self._lock:
            self._commit(result)
        return notes

    def save_wif(self):
        return wif.to_wif(self.draft)

    def _commit(self, result):
        if result != self.draft:
            self._history = (self._history + [self.draft])[-HISTORY_LIMIT:]
            self.draft = result
        return self.draft

    def undo(self):
        with self._lock:
            if self._history:
                self.draft = self._history.pop()
            return self.draft

    def state(self):
        """The draft, each treadle's drawdown row and undo availability, as plain data."""
        with self._lock:
            return {
                "draft": self.draft.to_dict(),
                "treadle_rows": ops.treadle_rows(self.draft),
                "can_undo": bool(self._history),
            }
