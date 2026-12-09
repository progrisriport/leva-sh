"""Compose the chrome every Leva screen shares around a body supplied by the subclass."""

from __future__ import annotations

from textual.app import ComposeResult
from textual.containers import Vertical
from textual.screen import Screen

from leva.tui.widgets import (
    DEFAULT_DURATION,
    TAGLINE,
    FooterBar,
    HeaderBox,
    StatusLine,
)


class LevaScreen(Screen[None]):
    """Base of every Leva screen: HeaderBox, the body, StatusLine and FooterBar (design system).

    Subclasses override `compose_body` only, never `compose`: the chrome stays identical on
    every screen, including error, progress and "terminal too narrow".
    """

    def __init__(
        self,
        *,
        tagline: str = TAGLINE,
        status_duration: float = DEFAULT_DURATION,
        name: str | None = None,
        id: str | None = None,
        classes: str | None = None,
    ) -> None:
        """Create the screen.

        Args:
            tagline: Text shown inside the header box.
            status_duration: Seconds a status message stays; 0 disables the auto-clear.
            name: Optional screen name.
            id: Optional screen id.
            classes: Optional CSS classes.
        """
        super().__init__(name=name, id=id, classes=classes)
        self._tagline = tagline
        self._status_duration = status_duration

    def compose(self) -> ComposeResult:
        yield HeaderBox(self._tagline)
        with Vertical(id="body"):
            yield from self.compose_body()
        yield StatusLine(self._status_duration)
        yield FooterBar()

    def compose_body(self) -> ComposeResult:
        """Yield the widgets of the screen body; the default body is empty."""
        yield from ()

    @property
    def header(self) -> HeaderBox:
        """The header box of this screen."""
        return self.query_one(HeaderBox)

    @property
    def status(self) -> StatusLine:
        """The status line of this screen."""
        return self.query_one(StatusLine)
