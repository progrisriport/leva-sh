"""Key bindings the lists of the TUI share: `j` and `k` move the highlight like `↓` and `↑`."""

from __future__ import annotations

from typing import Final

from textual.binding import Binding, BindingType

MOVE_KEYS: Final[tuple[BindingType, ...]] = (
    Binding("j", "cursor_down", "Down", show=False),
    Binding("k", "cursor_up", "Up", show=False),
)
