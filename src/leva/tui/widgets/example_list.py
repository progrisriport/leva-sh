"""List the examples of a card: curated first, then tldr under a label; Enter or click copies."""

from __future__ import annotations

from collections.abc import Sequence
from typing import ClassVar, Final

from rich.text import Text
from textual import on
from textual.binding import BindingType
from textual.containers import VerticalScroll
from textual.geometry import Region
from textual.widgets import OptionList
from textual.widgets.option_list import Option

from leva.model import Example
from leva.placeholders import to_plain
from leva.tui.messages import CopyRequested
from leva.tui.theme import STYLE_ACCENT
from leva.tui.widgets._keys import MOVE_KEYS

TLDR_LABEL: Final = "from tldr-pages"

_INDENT: Final = "  "


def example_prompt(example: Example) -> Text:
    """Build the option of `example`: its description, the plain command and a danger line.

    The description and the command have no style of their own, so the list's normal and
    highlight styles colour them (the selected example turns accent and bold). Only the
    `[danger] <reason>` line carries a style. Lines wrap, they are never cropped.
    """
    text = Text(f"{example.desc}\n{_INDENT}{to_plain(example.cmd)}")
    if example.danger is not None:
        text.append("\n")
        text.append(f"{_INDENT}[danger] {example.danger}", STYLE_ACCENT)
    return text


class ExampleList(OptionList):
    """Examples of a card; Enter, click or `c` (bound on `CardView`) copies the selected one."""

    BINDINGS: ClassVar[list[BindingType]] = [*MOVE_KEYS]

    def __init__(
        self,
        examples: Sequence[Example] = (),
        *,
        limit: int | None = None,
        id: str | None = None,
        classes: str | None = None,
    ) -> None:
        """Create the list.

        Args:
            examples: Examples to show, curated first (as `Card.examples` orders them).
            limit: Show only the first `limit` examples; None shows all.
            id: Optional widget id.
            classes: Optional CSS classes.

        Raises:
            ValueError: If `limit` is below 1.
        """
        if limit is not None and limit < 1:
            raise ValueError(f"limit must be >= 1, got {limit}")
        super().__init__(id=id, classes=classes)
        self._limit = limit
        self._examples: tuple[Example, ...] = ()
        self._by_index: dict[int, Example] = {}
        self.show(examples)

    @property
    def examples(self) -> tuple[Example, ...]:
        """The examples shown, in order (the label is not one)."""
        return self._examples

    @property
    def selected(self) -> Example | None:
        """The highlighted example, or None when the list is empty."""
        index = self.highlighted
        return None if index is None else self._by_index.get(index)

    def show(self, examples: Sequence[Example]) -> None:
        """Replace the rows with `examples` and highlight the first one.

        A disabled `TLDR_LABEL` row precedes the first tldr example; the cursor skips it.
        """
        shown = tuple(examples if self._limit is None else examples[: self._limit])
        self._examples = shown
        self._by_index = {}
        options: list[Option] = []
        previous_source = None
        for example in shown:
            if example.source == "tldr" and previous_source != "tldr":
                options.append(Option(TLDR_LABEL, disabled=True))
            previous_source = example.source
            self._by_index[len(options)] = example
            options.append(Option(example_prompt(example)))
        self.clear_options()
        self.add_options(options)
        if self._by_index:
            self.highlighted = min(self._by_index)

    @on(OptionList.OptionSelected)
    def _selected(self, event: OptionList.OptionSelected) -> None:
        event.stop()
        example = self._by_index.get(event.option_index)
        if example is not None:
            self.post_message(CopyRequested(example))


class OverviewExampleList(ExampleList):
    """The example list inside the scrolling Overview body, which it scrolls instead of itself.

    Moving the cursor brings the selected example into view; showing a card does not, so the card
    opens at its first line. The page keys are left to `CardView`, which scrolls the body.
    """

    _PAGE_ACTIONS: Final = frozenset({"page_up", "page_down", "first", "last"})

    _follow = False  # whether the body follows the cursor: only after a cursor key

    def show(self, examples: Sequence[Example]) -> None:
        """Replace the rows without scrolling the body."""
        self._follow = False
        super().show(examples)

    def check_action(self, action: str, parameters: tuple[object, ...]) -> bool | None:
        """Disable the page actions, so that their keys reach `CardView`."""
        return action not in self._PAGE_ACTIONS and super().check_action(action, parameters)

    def action_cursor_up(self) -> None:
        self._follow = True
        super().action_cursor_up()

    def action_cursor_down(self) -> None:
        self._follow = True
        super().action_cursor_down()

    def scroll_to_highlight(self, top: bool = False) -> None:
        """Scroll the Overview body to the selected example once the cursor was moved."""
        super().scroll_to_highlight(top)
        body = self.parent
        index = self.highlighted
        if not self._follow or index is None or not isinstance(body, VerticalScroll):
            return
        # Textual has no public way to ask for the lines of an option; the base method reads these
        # two as well, and finds no line before the first layout.
        line = self._index_to_line.get(index)
        if line is None:
            return
        rows = Region(0, line, self.size.width, self._heights[index])
        region = rows.translate(self.virtual_region.offset)
        body.scroll_to_region(region, animate=False, top=top)
