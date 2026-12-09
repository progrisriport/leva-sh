"""Pilot host app for TUI tests: shows one screen under the Leva theme and records messages."""

from __future__ import annotations

from collections.abc import Callable
from typing import Any, Final, TypeVar

from textual.app import App
from textual.message import Message
from textual.pilot import Pilot
from textual.screen import Screen

from leva.tui.theme import STYLESHEET, THEME, THEME_NAME

M = TypeVar("M", bound=Message)

WIDE: Final = (120, 40)
MEDIUM: Final = (80, 30)


class HostApp(App[None]):
    """Minimal app with the Leva theme and stylesheet that shows one screen, for Pilot tests.

    Every message that reaches the app is kept in ``received`` so tests can assert on what a
    screen posted (``app.messages_of(OpenCard)``).
    """

    CSS_PATH = STYLESHEET

    def __init__(self, screen_factory: Callable[[], Screen[Any]]) -> None:
        super().__init__()
        self._screen_factory = screen_factory
        self.received: list[Message] = []
        self.register_theme(THEME)
        self.theme = THEME_NAME

    def on_mount(self) -> None:
        self.push_screen(self._screen_factory())

    # Textual has no public catch-all handler: `_on_message` dispatches every message and
    # event, so overriding this private hook is acceptable in test support only.
    async def _on_message(self, message: Message) -> None:
        self.received.append(message)
        await super()._on_message(message)

    def messages_of(self, kind: type[M]) -> list[M]:
        """Return the received messages that are instances of ``kind``, in arrival order."""
        return [message for message in self.received if isinstance(message, kind)]


async def type_text(pilot: Pilot[None], text: str) -> None:
    """Press each character of ``text`` in turn; a space is the ``space`` key."""
    for char in text:
        await pilot.press("space" if char == " " else char)
