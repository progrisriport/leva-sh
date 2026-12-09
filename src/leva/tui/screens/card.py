"""Full-screen card with history: breadcrumb, back and forward (UX.md §3.2)."""

from __future__ import annotations

from collections.abc import Callable
from functools import partial
from typing import ClassVar

from textual import on
from textual.app import ComposeResult
from textual.binding import Binding, BindingType

from leva.clipboard import Clipboard
from leva.library import Card, Library
from leva.model import LevaError
from leva.tui._copy import copy_example
from leva.tui.messages import CopyRequested
from leva.tui.screens.base import LevaScreen
from leva.tui.widgets import (
    DEFAULT_DURATION,
    SUBCOMMAND_NOT_FOUND,
    CardView,
    Crumb,
    RelatedList,
    SubcommandList,
    no_entry_message,
)


class CardScreen(LevaScreen):
    """Show one `Card` in a `CardView`; the library's history drives back and forward.

    Back at the oldest card, a click on `search` and Esc all return to the previous screen.
    """

    BINDINGS: ClassVar[list[BindingType]] = [
        Binding("escape", "close", "back", key_display="Esc"),
        Binding("backspace,alt+left", "back", "Back", show=False),
        Binding("alt+right", "forward", "Forward", show=False),
    ]

    def __init__(
        self,
        library: Library,
        card: Card,
        clipboard: Clipboard,
        *,
        status_duration: float = DEFAULT_DURATION,
    ) -> None:
        """Create the screen.

        Args:
            library: Source of the history; the screen never queries the index itself.
            card: The card to show first; it should be the current card of the history.
            clipboard: Where `c`, Enter or a click on an example copies it.
            status_duration: Seconds a status message stays; 0 disables the auto-clear.
        """
        super().__init__(status_duration=status_duration)
        self._library = library
        self._card = card
        self._clipboard = clipboard

    def compose_body(self) -> ComposeResult:
        yield CardView(id="card")

    def on_mount(self) -> None:
        view = self._view
        view.show(self._card, self._library.trail())
        view.focus_content()

    def on_copy_requested(self, message: CopyRequested) -> None:
        message.stop()
        copy_example(self._clipboard, self.status, message.example)

    @property
    def card(self) -> Card:
        """The card shown now."""
        return self._card

    @property
    def _view(self) -> CardView:
        return self.query_one(CardView)

    def action_close(self) -> None:
        self.app.pop_screen()

    def action_back(self) -> None:
        """Show the previous card, or leave the screen at the oldest one."""
        card = self._library.back()
        if card is None:
            self.app.pop_screen()
        else:
            self._show(card)

    def action_forward(self) -> None:
        """Show the next card; nothing happens at the newest one."""
        card = self._library.forward()
        if card is not None:
            self._show(card)

    @on(Crumb.Selected)
    def _crumb_selected(self, event: Crumb.Selected) -> None:
        """Go back to the clicked card (`search` leaves the screen); the current one is a no-op."""
        event.stop()
        if event.index == 0:
            self.app.pop_screen()
            return
        card = None
        for _ in range(len(self._library.trail()) - event.index):
            card = self._library.back()
        if card is not None:
            self._show(card)

    @on(SubcommandList.Opened)
    def _subcommand_opened(self, event: SubcommandList.Opened) -> None:
        """Open the chosen subcommand: its own page, or a card synthesized from the parent."""
        event.stop()
        name = event.subcommand.name
        self._follow(
            lambda: self._library.open_subcommand(self._card, name),
            partial(self.status.error, SUBCOMMAND_NOT_FOUND),
        )

    @on(RelatedList.Opened)
    def _related_opened(self, event: RelatedList.Opened) -> None:
        """Open the chosen related command; a name without an entry is only a hint."""
        event.stop()
        name = event.name
        self._follow(
            lambda: self._library.open(name),
            partial(self.status.hint, no_entry_message(name)),
        )

    def _follow(self, find: Callable[[], Card | None], on_missing: Callable[[], None]) -> None:
        """Show the card `find` returns; report a `LevaError`, call `on_missing` for no card."""
        try:
            card = find()
        except LevaError as exc:
            self.status.report(exc)
            return
        if card is None:
            on_missing()
        else:
            self._show(card)

    def _show(self, card: Card) -> None:
        self._card = card
        self._view.show(card, self._library.trail())
