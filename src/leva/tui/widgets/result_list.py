"""List search results (or recent cards) as rows: name, origin tag, summary and matched intent."""

from __future__ import annotations

from collections.abc import Sequence
from typing import ClassVar, Final

from rich.text import Text
from textual import on
from textual.binding import Binding, BindingType
from textual.message import Message
from textual.widgets import OptionList
from textual.widgets.option_list import Option

from leva.library import SearchResult
from leva.model import Kind, Origin
from leva.tui.theme import STYLE_SECONDARY

NAME_COLUMN_MAX: Final = 20
_DEFAULT_SECTION: Final = "1"


def result_tag(result: SearchResult) -> str:
    """Return the origin tag of a row: `[zsh builtin]`, `[macos 8]`, `[homebrew]` or `(man)`.

    A command of macOS in section 1, the ordinary case, has no tag (D-082).
    """
    if result.kind is Kind.BUILTIN:
        return f"[{result.origin.value} builtin]"
    section = result.section
    suffix = "" if section is None or section == _DEFAULT_SECTION else f" {section}"
    if result.kind is Kind.MANPAGE_ONLY:
        return f"(man{suffix})"
    if result.origin is Origin.MACOS and not suffix:
        return ""
    return f"[{result.origin.value}{suffix}]"


def result_prompt(result: SearchResult, name_width: int, *, show_via: bool = True) -> Text:
    """Build the row of `result`: name, tag, summary, then `via: <intent>` if it matched one.

    The name has no style of its own, so the list's normal and highlight styles colour it (the
    selected row turns accent and bold). Lines never wrap.
    """
    line = Text(no_wrap=True, overflow="ellipsis")
    line.append(result.name.ljust(name_width))
    for part in (result_tag(result), result.summary):
        if part:
            line.append("  ")
            line.append(part, STYLE_SECONDARY)
    if show_via and result.via is not None:
        line.append(f"\n  via: {result.via}", STYLE_SECONDARY)
    return line


def more_label(count: int) -> str:
    """Return the text of the row that stands for `count` weak results."""
    return f"{count} more, less likely"


class ResultList(OptionList):
    """Ranked search results (or recent cards); Enter or click opens one."""

    BINDINGS: ClassVar[list[BindingType]] = [
        Binding("j", "cursor_down", "Down", show=False),
        Binding("k", "cursor_up", "Up", show=False),
        Binding("g", "first", "First", show=False),
        Binding("G", "last", "Last", show=False),
    ]

    class Opened(Message):
        """A result was chosen with Enter or a click."""

        def __init__(self, result_list: ResultList, result: SearchResult) -> None:
            super().__init__()
            self.result_list = result_list
            self.result = result

        @property
        def control(self) -> ResultList:
            return self.result_list

    class Moved(Message):
        """The highlight moved to `result`, or to nothing (`None`) when the list is empty."""

        def __init__(self, result_list: ResultList, result: SearchResult | None) -> None:
            super().__init__()
            self.result_list = result_list
            self.result = result

        @property
        def control(self) -> ResultList:
            return self.result_list

    def __init__(
        self, *, show_via: bool = True, id: str | None = None, classes: str | None = None
    ) -> None:
        """Create an empty list.

        Args:
            show_via: Show the `via: <intent>` line of rows that matched a curated intent.
            id: Optional widget id.
            classes: Optional CSS classes.
        """
        super().__init__(id=id, classes=classes)
        self._show_via = show_via
        self._results: tuple[SearchResult, ...] = ()
        self._weak: tuple[SearchResult, ...] = ()

    @property
    def results(self) -> tuple[SearchResult, ...]:
        """The results shown, in row order (without the ones behind the "more" row)."""
        return self._results

    @property
    def highlighted_result(self) -> SearchResult | None:
        """The result under the cursor; None when the list is empty or on the "more" row."""
        index = self.highlighted
        return None if index is None else self._result_at(index)

    def show(self, results: Sequence[SearchResult]) -> None:
        """Replace the rows with `results` and highlight the first one.

        Weak results wait behind a last row, "<n> more, less likely"; choosing it shows them.
        Names are padded to the widest one, at most `NAME_COLUMN_MAX` columns. An empty list
        posts `Moved(None)`.
        """
        strong = tuple(item for item in results if not item.weak)
        self._weak = tuple(item for item in results if item.weak)
        self._fill(strong)
        if strong:
            self.highlighted = 0
        else:
            self.post_message(self.Moved(self, None))

    def show_weak(self) -> bool:
        """Show the weak results when the cursor is on the "more" row; return whether it was."""
        index = self.highlighted
        if not self._weak or index != len(self._results):
            return False
        results = self._results + self._weak
        self._weak = ()
        self._fill(results)
        self.highlighted = index
        return True

    def _fill(self, results: tuple[SearchResult, ...]) -> None:
        self._results = results
        width = min(max((len(item.name) for item in results), default=0), NAME_COLUMN_MAX)
        self.clear_options()
        self.add_options(
            Option(result_prompt(item, width, show_via=self._show_via)) for item in results
        )
        if self._weak:
            self.add_option(Option(Text(more_label(len(self._weak)), STYLE_SECONDARY)))

    @on(OptionList.OptionSelected)
    def _selected(self, event: OptionList.OptionSelected) -> None:
        event.stop()
        if self.show_weak():
            return
        result = self._result_at(event.option_index)
        if result is not None:
            self.post_message(self.Opened(self, result))

    @on(OptionList.OptionHighlighted)
    def _highlighted(self, event: OptionList.OptionHighlighted) -> None:
        event.stop()
        result = self._result_at(event.option_index)
        if result is not None:
            self.post_message(self.Moved(self, result))

    def _result_at(self, index: int) -> SearchResult | None:
        """Return the result at `index`; None on the "more" row or after a later `show` call."""
        return self._results[index] if 0 <= index < len(self._results) else None
