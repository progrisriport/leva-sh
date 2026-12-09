"""Messages the screens post to the app, so a screen never needs to know the others."""

from __future__ import annotations

from textual.message import Message

from leva.library import Card
from leva.model import Example


class OpenCard(Message):
    """Ask the app to show `card` on the card screen (posted by a screen, handled by LevaApp)."""

    def __init__(self, card: Card) -> None:
        super().__init__()
        self.card = card


class CopyRequested(Message):
    """Ask the screen to copy `example` (None: nothing is selected)."""

    def __init__(self, example: Example | None) -> None:
        super().__init__()
        self.example = example
