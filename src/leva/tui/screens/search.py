"""Home screen: a search box, the ranked results, Recent and the "Start here" panel (UX.md §3.1)."""

from __future__ import annotations

from collections.abc import Callable
from functools import partial
from typing import ClassVar, Final, Literal, TypeAlias, TypeVar

from rich.text import Text
from textual import events, on
from textual.app import ComposeResult
from textual.binding import Binding, BindingType
from textual.containers import Container, Vertical
from textual.timer import Timer
from textual.widget import Widget
from textual.widgets import Input, OptionList, Static

from leva.clipboard import Clipboard
from leva.library import Card, Library, SearchResult
from leva.model import LevaError
from leva.tui._copy import copy_example
from leva.tui.layout import is_wide
from leva.tui.messages import CopyRequested, OpenCard
from leva.tui.screens.base import LevaScreen
from leva.tui.theme import STYLE_SECONDARY
from leva.tui.widgets import (
    DEFAULT_DURATION,
    SUBCOMMAND_NOT_FOUND,
    CardView,
    ManualView,
    RelatedList,
    ResultList,
    SubcommandList,
    no_entry_message,
)

DEFAULT_DEBOUNCE: Final = 0.03
RECENT_LIMIT: Final = 10
TRY_QUERIES: Final = (
    "compress a folder",
    "find text in files",
    "list running processes",
    "copy to clipboard",
)
NO_MATCH_HINT: Final = "Try fewer words, or a command name."
ENTRY_NOT_FOUND: Final = "entry not found"

_LEGEND: Final = (
    ("[macos]", "installed with macOS"),
    ("[homebrew]", "installed by Homebrew"),
    ("[zsh builtin]", "built into zsh"),
    ("[bash builtin]", "built into bash"),
    ("(man)", "manual page only"),
)
_LIST_ACTIONS: Final = frozenset(
    {
        "open_highlighted",
        "results_down",
        "results_up",
        "results_page_down",
        "results_page_up",
    }
)
_LEGEND_GAP: Final = 2
_NEAREST_SEPARATOR: Final = " · "

_View: TypeAlias = Literal["home", "results", "nomatch"]
_W = TypeVar("_W", bound=Widget)


def _legend_text() -> Text:
    """Return the badge legend: one line per badge, the descriptions aligned."""
    width = max(len(badge) for badge, _ in _LEGEND) + _LEGEND_GAP
    lines = [f"{badge.ljust(width)}{meaning}" for badge, meaning in _LEGEND]
    return Text("\n".join(lines), style=STYLE_SECONDARY)


def _no_match_text(query: str, nearest: list[str]) -> Text:
    """Return the no-match message, plus the nearest names in secondary when there are any."""
    text = Text(f'No match for "{query}". {NO_MATCH_HINT}')
    if nearest:
        text.append("\n")
        text.append("Nearest: " + _NEAREST_SEPARATOR.join(nearest), STYLE_SECONDARY)
    return text


def _boxed(widget: _W, title: str) -> _W:
    """Give `widget` the `box` class and its border title."""
    widget.add_class("box")
    widget.border_title = title
    return widget


class SearchScreen(LevaScreen):
    """Search box over ranked results; Enter opens the highlighted one through `OpenCard`.

    With an empty query the screen shows the session's Recent list and the "Start here" panel;
    with a query that matches nothing, a hint and the nearest names. The screen never knows the
    card screen: it posts `OpenCard` and the app routes it. At 100 columns and more it takes the
    `-wide` class (two columns).
    """

    BINDINGS: ClassVar[list[BindingType]] = [
        Binding("slash", "focus_query", "search", key_display="/"),
        # Priority: the focused Input binds these keys itself (hidden: scroll, submit), which would
        # keep them out of the footer. `check_action` leaves `#try` to its own keys.
        Binding("down", "results_down", "move", key_display="↑↓", priority=True),
        Binding("up", "results_up", "Up", show=False, priority=True),
        Binding("pagedown", "results_page_down", "Page down", show=False, priority=True),
        Binding("pageup", "results_page_up", "Page up", show=False, priority=True),
        Binding("enter", "open_highlighted", "open", key_display="Enter", priority=True),
    ]

    def __init__(
        self,
        library: Library,
        clipboard: Clipboard,
        *,
        query: str = "",
        debounce: float = DEFAULT_DEBOUNCE,
        limit: int = 50,
        status_duration: float = DEFAULT_DURATION,
    ) -> None:
        """Create the screen.

        Args:
            library: Source of results and cards.
            clipboard: Where `c` in the preview copies the selected example.
            query: Text to search on mount (without debounce); empty shows the home state.
            debounce: Seconds to wait after the last keystroke before searching; 0 searches at once.
            limit: Maximum number of results.
            status_duration: Seconds a status message stays; 0 disables the auto-clear.

        Raises:
            ValueError: If `debounce` is negative or `limit` is below 1.
        """
        if debounce < 0:
            raise ValueError(f"debounce must be >= 0, got {debounce}")
        if limit < 1:
            raise ValueError(f"limit must be >= 1, got {limit}")
        super().__init__(status_duration=status_duration)
        self._library = library
        self._clipboard = clipboard
        self._initial_query = query
        self._debounce = debounce
        self._limit = limit
        self._timer: Timer | None = None
        self._searched = ""
        self._recent: tuple[SearchResult, ...] = ()
        self._current_view: _View = "home"
        self._previewed: int | None = None

    def compose_body(self) -> ComposeResult:
        with Container(id="columns"):
            with Vertical(id="left"):
                box = Input(placeholder="type a command or what you want to do", id="query")
                box.border_title = "Search"
                yield box
                yield _boxed(ResultList(id="results"), "Results")
                yield _boxed(Static(id="nomatch", markup=False), "Results  0")
                yield _boxed(ResultList(show_via=False, id="recent"), "Recent")
            with Vertical(id="right"):
                preview = CardView(breadcrumb=False, id="preview")
                preview.display = False
                yield preview
                with _boxed(Vertical(id="start"), "Start here"):
                    yield OptionList(*TRY_QUERIES, id="try")
                    yield Static(_legend_text(), id="legend", markup=False)

    def on_mount(self) -> None:
        self._apply_layout()
        self._show_view("home")
        self.focus_query()
        if self._initial_query:
            self.set_query(self._initial_query)

    def on_resize(self, _event: events.Resize) -> None:
        self._apply_layout()

    @property
    def query_text(self) -> str:
        """The text in the search box."""
        return self.query_one("#query", Input).value

    @property
    def recent(self) -> tuple[SearchResult, ...]:
        """Results opened from this screen, newest first (at most `RECENT_LIMIT`)."""
        return self._recent

    def set_query(self, text: str) -> None:
        """Put `text` in the search box and search at once, without the debounce."""
        self._stop_timer()
        self.query_one("#query", Input).value = text
        self._run_search(text)

    def focus_query(self) -> None:
        """Move the focus to the search box."""
        self.query_one("#query", Input).focus()

    def check_action(
        self,
        action: str,
        parameters: tuple[object, ...],  # noqa: ARG002 - signature fixed by Textual
    ) -> bool | None:
        """Disable movement and Enter of the screen while another list or the manual has the focus.

        That list is "Start here" or an example, subcommand or related list of the preview; each,
        like the preview's manual, uses the keys itself.
        """
        if action in _LIST_ACTIONS:
            focused = self.focused
            if isinstance(focused, ManualView):
                return False
            return not (isinstance(focused, OptionList) and not isinstance(focused, ResultList))
        return True

    def action_focus_query(self) -> None:
        self.focus_query()

    def action_open_highlighted(self) -> None:
        """Open the highlighted row of the focused result list, else of `#results`."""
        result = self._active_list().highlighted_result
        if result is not None:
            self._open(result)

    def action_results_down(self) -> None:
        self._active_list().action_cursor_down()

    def action_results_up(self) -> None:
        self._active_list().action_cursor_up()

    def action_results_page_down(self) -> None:
        self._active_list().action_page_down()  # type: ignore[no-untyped-call]  # Textual lacks hints

    def action_results_page_up(self) -> None:
        self._active_list().action_page_up()  # type: ignore[no-untyped-call]  # Textual lacks hints

    @on(Input.Changed, "#query")
    def _query_changed(self, event: Input.Changed) -> None:
        event.stop()
        if self.query_text == self._searched:
            return
        self._stop_timer()
        if self._debounce == 0:
            self._search_current()
        else:
            self._timer = self.set_timer(self._debounce, self._search_current)

    def on_copy_requested(self, message: CopyRequested) -> None:
        message.stop()
        copy_example(self._clipboard, self.status, message.example)

    @on(ResultList.Opened)
    def _result_opened(self, event: ResultList.Opened) -> None:
        event.stop()
        self._open(event.result)

    @on(SubcommandList.Opened)
    def _subcommand_opened(self, event: SubcommandList.Opened) -> None:
        """Open a subcommand of the previewed card (the preview follows the highlight)."""
        event.stop()
        name = event.subcommand.name
        self._open_from_preview(
            lambda parent: self._library.open_subcommand(parent, name),
            partial(self.status.error, SUBCOMMAND_NOT_FOUND),
        )

    @on(RelatedList.Opened)
    def _related_opened(self, event: RelatedList.Opened) -> None:
        """Open a related command of the previewed card; a name without an entry is a hint."""
        event.stop()
        name = event.name
        self._open_from_preview(
            lambda _parent: self._library.open(name),
            partial(self.status.hint, no_entry_message(name)),
        )

    @on(ResultList.Moved, "#results")
    def _result_moved(self, _event: ResultList.Moved) -> None:
        self._refresh_preview()

    @on(OptionList.OptionSelected, "#try")
    def _try_selected(self, event: OptionList.OptionSelected) -> None:
        event.stop()
        self.set_query(TRY_QUERIES[event.option_index])
        self.focus_query()

    @property
    def _results_list(self) -> ResultList:
        return self.query_one("#results", ResultList)

    def _active_list(self) -> ResultList:
        """The focused result list, else `#results` (the keys work from the search box too)."""
        focused = self.focused
        return focused if isinstance(focused, ResultList) else self._results_list

    def _apply_layout(self) -> None:
        self.set_class(is_wide(self.size.width), "-wide")
        self._refresh_preview()

    def _stop_timer(self) -> None:
        if self._timer is not None:
            self._timer.stop()
            self._timer = None

    def _search_current(self) -> None:
        self._timer = None
        self._run_search(self.query_text)

    def _run_search(self, query: str) -> None:
        """Search for `query`, show the matching state and report a library failure."""
        self._searched = query
        results: list[SearchResult] = []
        view: _View = "home"
        if query.strip():
            try:
                results = self._library.search(query, self._limit)
                nearest = [] if results else self._library.nearest_names(query)
            except LevaError as exc:
                self.status.report(exc)
            else:
                view = "results" if results else "nomatch"
                self._describe(query, results, nearest)
        self._results_list.show(results)
        self._show_view(view)

    def _describe(self, query: str, results: list[SearchResult], nearest: list[str]) -> None:
        """Set the titles and the no-match text for a finished search."""
        self._results_list.border_title = f"Results  {len(results)}"
        self.query_one("#nomatch", Static).update(_no_match_text(query, nearest))

    def _show_view(self, view: _View) -> None:
        """Show the widgets of `view` and hide the others; hide `#right` when it is empty."""
        self._current_view = view
        self._results_list.display = view == "results"
        self.query_one("#nomatch").display = view == "nomatch"
        self.query_one("#recent").display = view == "home" and bool(self._recent)
        self.query_one("#start").display = view == "home"
        self.set_class(view == "home", "-home")
        self._refresh_preview()

    def _refresh_preview(self) -> None:
        """Show the card of the highlighted result in `#preview`, only when it has room (D-028).

        The preview needs the wide layout, the results view and a highlighted result; it never
        queries the index otherwise and never records history. `#right` hides when empty.
        """
        preview = self.query_one("#preview", CardView)
        result = self._previewable_result()
        if result is None:
            self._hide_preview(preview)
        elif result.entry_id != self._previewed:
            self._load_preview(preview, result)
        right = self.query_one("#right")
        right.display = any(child.display for child in right.children)

    def _previewable_result(self) -> SearchResult | None:
        """The highlighted result when the preview may show, else None."""
        if not self.has_class("-wide") or self._current_view != "results":
            return None
        return self._results_list.highlighted_result

    def _load_preview(self, preview: CardView, result: SearchResult) -> None:
        """Fill the preview with the card of `result`; a library failure hides it."""
        try:
            card = self._library.card(result.entry_id)
        except LevaError as exc:
            self.status.report(exc)
            card = None
        if card is None:
            self._hide_preview(preview)
            return
        preview.show(card)
        preview.display = True
        self._previewed = result.entry_id

    def _hide_preview(self, preview: CardView) -> None:
        preview.display = False
        self._previewed = None

    def _open(self, result: SearchResult) -> None:
        """Ask the app to show the card of `result`; remember the result in Recent."""
        try:
            card = self._library.open_result(result.entry_id)
        except LevaError as exc:
            self.status.report(exc)
            return
        if card is None:
            self.status.error(ENTRY_NOT_FOUND)
            return
        self._remember(result)
        self.post_message(OpenCard(card))

    def _open_from_preview(
        self, find: Callable[[Card], Card | None], on_missing: Callable[[], None]
    ) -> None:
        """Open the previewed result, then the card `find` returns for it, and show that card.

        The history is reset to the previewed card first (D-028), so the trail is
        ``[parent, target]``; the previewed result goes to Recent. Nothing is posted when the
        target is missing (`on_missing` runs) or the library fails.
        """
        result = self._results_list.highlighted_result
        if result is None:
            return
        try:
            parent = self._library.open_result(result.entry_id)
            target = None if parent is None else find(parent)
        except LevaError as exc:
            self.status.report(exc)
            return
        if parent is None:
            self.status.error(ENTRY_NOT_FOUND)
        elif target is None:
            on_missing()
        else:
            self._remember(result)
            self.post_message(OpenCard(target))

    def _remember(self, result: SearchResult) -> None:
        older = [item for item in self._recent if item.entry_id != result.entry_id]
        self._recent = (result, *older)[:RECENT_LIMIT]
        self.query_one("#recent", ResultList).show(self._recent)
