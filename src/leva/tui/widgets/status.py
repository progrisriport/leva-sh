"""Show one line of feedback above the footer and clear it after a while."""

from __future__ import annotations

from functools import partial
from typing import Final, Literal, TypeAlias

from textual.timer import Timer
from textual.widgets import Static

from leva.model import LevaError

Tone: TypeAlias = Literal["success", "error", "caution", "hint"]

DEFAULT_DURATION: Final = 3.0


class StatusLine(Static):
    """One-line feedback above the footer; clears itself after `duration` seconds.

    The tone picks the colour through a CSS class (`-success`, `-error`, `-caution`, `-hint`);
    the colours live in `leva.tcss`.
    """

    def __init__(self, duration: float = DEFAULT_DURATION, *, id: str | None = None) -> None:
        """Create an empty status line.

        Args:
            duration: Seconds a message stays; 0 keeps every message until the next one.
            id: Optional widget id.

        Raises:
            ValueError: If `duration` is negative.
        """
        if duration < 0:
            raise ValueError(f"duration must be >= 0, got {duration}")
        super().__init__("", markup=False, id=id)
        self._duration = duration
        self._message = ""
        self._tone: Tone | None = None
        self._generation = 0
        self._timer: Timer | None = None

    @property
    def message(self) -> str:
        """The text shown, or an empty string."""
        return self._message

    @property
    def tone(self) -> Tone | None:
        """The tone of the message shown, or None when empty."""
        return self._tone

    def success(self, text: str) -> None:
        """Show `text` in the success colour (`copied: ls -la`)."""
        self._show("success", text)

    def error(self, text: str) -> None:
        """Show `text` in the error colour."""
        self._show("error", text)

    def caution(self, text: str) -> None:
        """Show `text` in the accent colour (`copied (danger): ...`)."""
        self._show("caution", text)

    def hint(self, text: str) -> None:
        """Show `text` in the secondary colour (`press r again to rebuild`)."""
        self._show("hint", text)

    def report(self, exc: LevaError) -> None:
        """Show a user-facing failure as an error: `message` or `message: hint`."""
        self.error(exc.message if exc.hint is None else f"{exc.message}: {exc.hint}")

    def clear(self) -> None:
        """Remove the message and stop its pending timer."""
        self._stop_timer()
        self._generation += 1
        self._set("", None)

    def _show(self, tone: Tone, text: str) -> None:
        line = " ".join(text.split())
        if not line:
            self.clear()
            return
        self._stop_timer()
        self._generation += 1
        self._set(line, tone)
        if self._duration > 0:
            self._timer = self.set_timer(self._duration, partial(self._expire, self._generation))

    def _expire(self, generation: int) -> None:
        if generation == self._generation:
            self.clear()

    def _stop_timer(self) -> None:
        if self._timer is not None:
            self._timer.stop()
            self._timer = None

    def _set(self, message: str, tone: Tone | None) -> None:
        self.remove_class("-success", "-error", "-caution", "-hint")
        if tone is not None:
            self.add_class(f"-{tone}")
        self._message = message
        self._tone = tone
        self.update(message)
