"""List the subcommands of a card as rows (name and summary); Enter or a click opens one."""

from __future__ import annotations

from collections.abc import Sequence
from typing import ClassVar, Final

from rich.text import Text
from textual import on
from textual.binding import BindingType
from textual.message import Message
from textual.widgets import OptionList
from textual.widgets.option_list import Option

from leva.model import Subcommand
from leva.tui.theme import STYLE_SECONDARY
from leva.tui.widgets._keys import MOVE_KEYS
from leva.tui.widgets.result_list import NAME_COLUMN_MAX

SUBCOMMAND_NOT_FOUND: Final = "subcommand not found"


def subcommand_prompt(subcommand: Subcommand, name_width: int) -> Text:
    """Build the row of `subcommand`: the name padded to `name_width`, then the summary.

    The name has no style of its own, so the list's normal and highlight styles colour it. The
    summary is secondary; an empty summary leaves the name alone.
    """
    line = Text(no_wrap=True, overflow="ellipsis")
    line.append(subcommand.name.ljust(name_width))
    if subcommand.summary:
        line.append("  ")
        line.append(subcommand.summary, STYLE_SECONDARY)
    return line


class SubcommandList(OptionList):
    """Subcommands of a card; Enter or a click posts `Opened` for the chosen one."""

    BINDINGS: ClassVar[list[BindingType]] = [*MOVE_KEYS]

    class Opened(Message):
        """A subcommand was chosen with Enter or a click."""

        def __init__(self, subcommand_list: SubcommandList, subcommand: Subcommand) -> None:
            super().__init__()
            self.subcommand_list = subcommand_list
            self.subcommand = subcommand

        @property
        def control(self) -> SubcommandList:
            return self.subcommand_list

    def __init__(self, *, id: str | None = None, classes: str | None = None) -> None:
        """Create an empty list.

        Args:
            id: Optional widget id.
            classes: Optional CSS classes.
        """
        super().__init__(id=id, classes=classes)
        self._subcommands: tuple[Subcommand, ...] = ()

    @property
    def subcommands(self) -> tuple[Subcommand, ...]:
        """The subcommands shown, in row order."""
        return self._subcommands

    @property
    def highlighted_subcommand(self) -> Subcommand | None:
        """The subcommand under the cursor, or None when the list is empty."""
        index = self.highlighted
        return None if index is None else self._subcommand_at(index)

    def show(self, subcommands: Sequence[Subcommand]) -> None:
        """Replace the rows with `subcommands` and highlight the first one.

        Names are padded to the widest one, at most `NAME_COLUMN_MAX` columns.
        """
        self._subcommands = tuple(subcommands)
        width = min(max((len(item.name) for item in subcommands), default=0), NAME_COLUMN_MAX)
        self.clear_options()
        self.add_options(Option(subcommand_prompt(item, width)) for item in subcommands)
        if subcommands:
            self.highlighted = 0

    @on(OptionList.OptionSelected)
    def _selected(self, event: OptionList.OptionSelected) -> None:
        event.stop()
        subcommand = self._subcommand_at(event.option_index)
        if subcommand is not None:
            self.post_message(self.Opened(self, subcommand))

    def _subcommand_at(self, index: int) -> Subcommand | None:
        """Return the subcommand at `index`; None for an event that outlived a `show` call."""
        return self._subcommands[index] if 0 <= index < len(self._subcommands) else None
