"""List the keys of the app in groups, filterable by typing (UX.md §3.5)."""

from __future__ import annotations

from typing import ClassVar, Final, Literal, TypeAlias

from rich.text import Text
from textual import on
from textual.app import ComposeResult
from textual.binding import Binding, BindingType
from textual.containers import VerticalScroll
from textual.widgets import Input, Static

from leva.tui.screens.base import LevaScreen
from leva.tui.theme import STYLE_ACCENT, STYLE_SECONDARY, STYLE_TEXT
from leva.tui.widgets import DEFAULT_DURATION

KeyRow: TypeAlias = tuple[str, str]
KeyGroup: TypeAlias = tuple[str, tuple[KeyRow, ...]]

KEY_GROUPS: Final[tuple[KeyGroup, ...]] = (
    (
        "global",
        (
            ("/", "focus search"),
            ("?", "show or hide this help"),
            ("a", "about, licences"),
            ("Esc", "back, close"),
            ("q", "quit (not in text fields)"),
            ("ctrl+c", "quit"),
            ("r r", "rebuild the index (press twice)"),
        ),
    ),
    (
        "search",
        (
            ("↑↓  j k", "move"),
            ("pgup pgdn", "page"),
            ("g G", "first, last"),
            ("Enter", "open the card"),
        ),
    ),
    (
        "card",
        (
            ("1-5", "switch tab"),
            ("h l  ← →", "previous, next tab"),
            ("m", "manual tab"),
            ("↑↓", "select an example"),
            ("pgup pgdn  g G", "scroll the overview"),
            ("c  Enter", "copy the selected example"),
            ("Enter", "open the subcommand or related command"),
            ("backspace  alt+←", "back"),
            ("alt+→", "forward"),
            ("Esc", "back to search"),
        ),
    ),
    (
        "manual",
        (
            ("[ ]", "previous, next section"),
            ("↑↓  pgup pgdn", "scroll"),
            ("home end", "top, bottom"),
            ("shift+← →", "scroll sideways"),
        ),
    ),
)
NO_MATCH: Final = "no matching keys"
_KEY_GAP: Final = 2


def filter_groups(groups: tuple[KeyGroup, ...], text: str) -> tuple[KeyGroup, ...]:
    """Keep the rows whose key or description contains `text`; drop the groups left empty.

    The comparison ignores case and surrounding blanks; blank `text` keeps everything.
    """
    needle = text.strip().casefold()
    if not needle:
        return groups
    kept: list[KeyGroup] = []
    for name, rows in groups:
        matching = tuple(
            row for row in rows if needle in row[0].casefold() or needle in row[1].casefold()
        )
        if matching:
            kept.append((name, matching))
    return tuple(kept)


def _render(groups: tuple[KeyGroup, ...]) -> Text:
    """Render the groups: name in accent, key column in text colour, description in secondary."""
    if not groups:
        return Text(NO_MATCH, style=STYLE_SECONDARY)
    width = max(len(key) for _, rows in groups for key, _ in rows) + _KEY_GAP
    text = Text()
    for index, (name, rows) in enumerate(groups):
        if index:
            text.append("\n")
        text.append(name, style=STYLE_ACCENT)
        for key, description in rows:
            text.append("\n  ")
            text.append(key.ljust(width), style=STYLE_TEXT)
            text.append(description, style=STYLE_SECONDARY)
        text.append("\n")
    return text


class HelpScreen(LevaScreen):
    """Key reference: a filter box over a box listing the groups; Esc closes it.

    The list is taller than most terminals: the keys that scroll it work from the filter box.
    """

    BINDINGS: ClassVar[list[BindingType]] = [
        Binding("escape", "close", "close", key_display="Esc"),
        # Priority: the focused Input binds these keys itself, hidden (D-063).
        Binding("down", "scroll_keys('down')", "scroll", key_display="↑↓", priority=True),
        Binding("up", "scroll_keys('up')", "Scroll up", show=False, priority=True),
        Binding("pagedown", "scroll_keys('page_down')", "Page down", show=False, priority=True),
        Binding("pageup", "scroll_keys('page_up')", "Page up", show=False, priority=True),
    ]

    def __init__(self, *, status_duration: float = DEFAULT_DURATION) -> None:
        """Create the screen.

        Args:
            status_duration: Seconds a status message stays; 0 disables the auto-clear.
        """
        super().__init__(status_duration=status_duration)

    def compose_body(self) -> ComposeResult:
        box = Input(placeholder="filter keys", id="help-filter")
        box.border_title = "Filter"
        yield box
        keys = Static(_render(KEY_GROUPS), id="keys-body", classes="box", markup=False)
        keys.border_title = "Keys"
        with VerticalScroll(id="keys-scroll", can_focus=False):
            yield keys

    def on_mount(self) -> None:
        self.query_one("#help-filter", Input).focus()

    @on(Input.Changed, "#help-filter")
    def _filter_changed(self, event: Input.Changed) -> None:
        event.stop()
        self.query_one("#keys-body", Static).update(_render(filter_groups(KEY_GROUPS, event.value)))

    def action_scroll_keys(self, move: Literal["down", "up", "page_down", "page_up"]) -> None:
        """Scroll the key list by one line or one page."""
        keys = self.query_one("#keys-scroll", VerticalScroll)
        scroll = {
            "down": keys.scroll_down,
            "up": keys.scroll_up,
            "page_down": keys.scroll_page_down,
            "page_up": keys.scroll_page_up,
        }[move]
        scroll(animate=False)

    def action_close(self) -> None:
        self.app.pop_screen()
