"""Show a failure that stops the app from working: a missing or unreadable index."""

from __future__ import annotations

from rich.text import Text
from textual.app import ComposeResult
from textual.widgets import Static

from leva.model import LevaError
from leva.tui.screens.base import LevaScreen
from leva.tui.theme import STYLE_ERROR, STYLE_SECONDARY
from leva.tui.widgets import DEFAULT_DURATION


class ErrorScreen(LevaScreen):
    """A failure that stops the app from working (missing or unreadable index)."""

    def __init__(
        self,
        message: str,
        hint: str | None = None,
        *,
        status_duration: float = DEFAULT_DURATION,
    ) -> None:
        """Create the screen.

        Args:
            message: Short description of what went wrong, shown in the error colour.
            hint: What the user can do about it, shown in secondary; None shows nothing.
            status_duration: Seconds a status message stays; 0 disables the auto-clear.
        """
        super().__init__(status_duration=status_duration)
        self._message = message
        self._hint = hint

    @classmethod
    def from_error(
        cls, exc: LevaError, *, status_duration: float = DEFAULT_DURATION
    ) -> ErrorScreen:
        """Build the screen from the message and the hint of `exc`."""
        return cls(exc.message, exc.hint, status_duration=status_duration)

    def compose_body(self) -> ComposeResult:
        text = Text(self._message, style=STYLE_ERROR)
        if self._hint:
            text.append("\n")
            text.append(self._hint, style=STYLE_SECONDARY)
        box = Static(text, id="error-text", classes="box", markup=False)
        box.border_title = "Error"
        yield box
