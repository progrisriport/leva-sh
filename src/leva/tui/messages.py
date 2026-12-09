"""Messages the screens post to the app, so a screen never needs to know the others."""

from __future__ import annotations

from textual.message import Message

from leva.library import Card


class OpenCard(Message):
    """Ask the app to show `card` on the card screen (posted by a screen, handled by LevaApp)."""

    def __init__(self, card: Card) -> None:
        super().__init__()
        self.card = card
