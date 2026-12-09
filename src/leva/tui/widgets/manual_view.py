"""Show the man page sections of a card in their 80-column layout: no wrap, scrolls both ways."""

from __future__ import annotations

from collections.abc import Sequence
from typing import ClassVar, Final

from rich.segment import Segment
from rich.text import Text
from textual.binding import Binding, BindingType
from textual.geometry import Size
from textual.scroll_view import ScrollView
from textual.strip import Strip

from leva.model import Section
from leva.tui.theme import STYLE_ACCENT

NO_MANUAL: Final = "No manual page for this entry."
TAB_SIZE: Final = 8


def manual_lines(sections: Sequence[Section]) -> tuple[list[Text], tuple[int, ...]]:
    """Return the display lines and the line index of every heading.

    Per section: the heading (stripped) as one accent line, then the body lines with tabs
    expanded to `TAB_SIZE` and no other change, then one blank line between sections (not after
    the last). An empty body gives the heading alone.
    """
    lines: list[Text] = []
    headings: list[int] = []
    for index, section in enumerate(sections):
        if index:
            lines.append(Text(""))
        headings.append(len(lines))
        lines.append(Text(section.heading.strip(), style=STYLE_ACCENT))
        if section.body:
            lines.extend(Text(line.expandtabs(TAB_SIZE)) for line in section.body.split("\n"))
    return lines, tuple(headings)


class ManualView(ScrollView, can_focus=True, inherit_bindings=False):
    """Scrollable man page text, built only when `load` runs (the Manual tab is shown).

    Lines are never wrapped; wide lines scroll sideways with `shift+←` / `shift+→` or the
    mouse. Plain `←` / `→` are left to the card's tab switching, hence `inherit_bindings=False`.
    """

    BINDINGS: ClassVar[list[BindingType]] = [
        Binding("left_square_bracket", "previous_section", "section", key_display="[ ]"),
        Binding("right_square_bracket", "next_section", "Next section", show=False),
        Binding("up,k", "scroll_up", "Scroll up", show=False),
        Binding("down,j", "scroll_down", "Scroll down", show=False),
        Binding("pageup", "page_up", "Page up", show=False),
        Binding("pagedown,space", "page_down", "Page down", show=False),
        Binding("home,g", "scroll_home", "Top", show=False),
        Binding("end,G", "scroll_end", "Bottom", show=False),
        Binding("shift+left", "scroll_left", "Scroll left", show=False),
        Binding("shift+right", "scroll_right", "Scroll right", show=False),
    ]

    def __init__(self, *, id: str | None = None, classes: str | None = None) -> None:
        """Create an empty view; call `show` and then `load`.

        Args:
            id: Optional widget id.
            classes: Optional CSS classes.
        """
        super().__init__(id=id, classes=classes)
        self._sections: tuple[Section, ...] = ()
        self._strips: list[Strip] = []
        self._headings: tuple[int, ...] = ()
        self._loaded = False

    @property
    def loaded(self) -> bool:
        """Whether the lines of the current sections have been built."""
        return self._loaded

    @property
    def headings(self) -> tuple[int, ...]:
        """The line index of every heading; empty until `load`."""
        return self._headings

    @property
    def line_count(self) -> int:
        """The number of lines built; 0 until `load`."""
        return len(self._strips)

    def show(self, sections: Sequence[Section]) -> None:
        """Remember `sections` and drop any built text; nothing is rendered yet."""
        self._sections = tuple(sections)
        self._strips = []
        self._headings = ()
        self._loaded = False
        self.virtual_size = Size(0, 0)
        self.scroll_to(0, 0, animate=False)
        self.refresh()

    def load(self) -> None:
        """Build the lines once for the current sections and scroll to the top."""
        if self._loaded:
            return
        lines, self._headings = manual_lines(self._sections)
        base, console = self.rich_style, self.app.console
        # The widget colours under the line's own style (the heading accent). `Text.render`
        # ignores a whole-line `Text.style`, so each line becomes one styled segment.
        self._strips = [
            Strip([Segment(line.plain, base + console.get_style(line.style))]) for line in lines
        ]
        self._loaded = True
        width = max((strip.cell_length for strip in self._strips), default=0)
        self.virtual_size = Size(width, len(self._strips))
        self.scroll_to(0, 0, animate=False)
        self.refresh()

    def render_line(self, y: int) -> Strip:
        scroll_x, scroll_y = self.scroll_offset
        index = y + scroll_y
        if index >= len(self._strips):
            return Strip.blank(self.size.width, self.rich_style)
        return self._strips[index].crop(scroll_x, scroll_x + self.size.width)

    def action_previous_section(self) -> None:
        """Scroll to the last heading above the top line, or to the top when there is none."""
        above = [line for line in self._headings if line < self.scroll_y]
        self.scroll_to(y=above[-1] if above else 0, animate=False)

    def action_next_section(self) -> None:
        """Scroll to the first heading below the top line; stay when there is none."""
        below = [line for line in self._headings if line > self.scroll_y]
        if below:
            self.scroll_to(y=below[0], animate=False)
