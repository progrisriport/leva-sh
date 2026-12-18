"""List the related commands of a card as plain names; Enter or a click opens one."""

from __future__ import annotations

from collections.abc import Sequence
from typing import ClassVar

from rich.text import Text
from textual import on
from textual.binding import BindingType
from textual.message import Message
from textual.widgets import OptionList
from textual.widgets.option_list import Option

from leva.tui.widgets._keys import MOVE_KEYS


def no_entry_message(name: str) -> str:
    """Return the status-line hint for a related name that has no entry in the index."""
    return f"no entry for {name}"


class RelatedList(OptionList):
    """Related command names of a card; Enter or a click posts `Opened` for the chosen one.

    Names are not checked against the index: a related name may have no entry on this Mac.
    """

    BINDINGS: ClassVar[list[BindingType]] = [*MOVE_KEYS]

    class Opened(Message):
        """A related command was chosen with Enter or a click."""

        def __init__(self, related_list: RelatedList, name: str) -> None:
            super().__init__()
            self.related_list = related_list
            self.name = name

        @property
        def control(self) -> RelatedList:
            return self.related_list

    def __init__(self, *, id: str | None = None, classes: str | None = None) -> None:
        """Create an empty list.

        Args:
            id: Optional widget id.
            classes: Optional CSS classes.
        """
        super().__init__(id=id, classes=classes)
        self._names: tuple[str, ...] = ()

    @property
    def names(self) -> tuple[str, ...]:
        """The related names shown, in row order."""
        return self._names

    def show(self, names: Sequence[str]) -> None:
        """Replace the rows with one plain row per name and highlight the first one."""
        self._names = tuple(names)
        self.clear_options()
        self.add_options(Option(Text(name, no_wrap=True, overflow="ellipsis")) for name in names)
        if names:
            self.highlighted = 0

    @on(OptionList.OptionSelected)
    def _selected(self, event: OptionList.OptionSelected) -> None:
        event.stop()
        if 0 <= event.option_index < len(self._names):
            self.post_message(self.Opened(self, self._names[event.option_index]))
