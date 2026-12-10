"""Tell the user the terminal is too small, keeping the header and the footer (UX.md, D-012)."""

from __future__ import annotations

from typing import Final

from textual.app import ComposeResult
from textual.widgets import Static

from leva.tui.layout import MIN_COLS, MIN_ROWS
from leva.tui.screens.base import LevaScreen
from leva.tui.widgets import DEFAULT_DURATION

NARROW_TEXT: Final = f"terminal too narrow (min {MIN_COLS} cols)"
SHORT_TEXT: Final = f"terminal too short (min {MIN_ROWS} rows)"


def too_small(width: int, height: int) -> bool:
    """Return True when the terminal is below the minimum size of any layout."""
    return width < MIN_COLS or height < MIN_ROWS


def size_message(width: int, height: int) -> str:  # noqa: ARG001 - pairs with `too_small`
    """Return `NARROW_TEXT` when the terminal is too narrow, else `SHORT_TEXT`.

    The width wins: a terminal that is both too narrow and too short gets the narrow text.
    """
    return NARROW_TEXT if width < MIN_COLS else SHORT_TEXT


class NarrowScreen(LevaScreen):
    """Full-screen notice shown while the terminal is smaller than `MIN_COLS` x `MIN_ROWS`."""

    def __init__(
        self, width: int, height: int, *, status_duration: float = DEFAULT_DURATION
    ) -> None:
        """Create the screen.

        Args:
            width: Terminal columns.
            height: Terminal rows.
            status_duration: Seconds a status message stays; 0 disables the auto-clear.
        """
        super().__init__(status_duration=status_duration)
        self._message = size_message(width, height)

    def compose_body(self) -> ComposeResult:
        box = Static(self._message, id="size-message", classes="box", markup=False)
        box.border_title = "Terminal"
        yield box

    def update_size(self, width: int, height: int) -> None:
        """Show the message that fits the new size."""
        self._message = size_message(width, height)
        if self.is_mounted:
            self.query_one("#size-message", Static).update(self._message)

    @property
    def message(self) -> str:
        """The text shown now."""
        return self._message
