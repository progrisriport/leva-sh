"""Show a `Card`: box title, breadcrumb, lead line, five tabs and the Overview tab (UX.md §3.2)."""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from types import MappingProxyType
from typing import ClassVar, Final

from rich.text import Text
from textual import events, on
from textual.app import ComposeResult
from textual.binding import Binding, BindingType
from textual.containers import Horizontal, Vertical, VerticalScroll
from textual.content import Content
from textual.message import Message
from textual.widget import Widget
from textual.widgets import Static, TabbedContent, TabPane

from leva.library import Card
from leva.model import Example, Note
from leva.tui.messages import CopyRequested
from leva.tui.theme import STYLE_SECONDARY
from leva.tui.widgets.example_list import ExampleList, OverviewExampleList
from leva.tui.widgets.manual_view import NO_MANUAL, ManualView
from leva.tui.widgets.related_list import RelatedList
from leva.tui.widgets.subcommand_list import SubcommandList

TAB_IDS: Final = ("overview", "examples", "subcommands", "related", "manual")
TAB_TITLES: Final = ("1 Overview", "2 Examples", "3 Subcommands", "4 Related", "5 Manual")
NOTE_ORDER: Final = ("bsd-gnu", "zsh-bash", "macos", "safety")
NOTE_LABELS: Final[Mapping[str, str]] = MappingProxyType(
    {
        "bsd-gnu": "[bsd]",
        "zsh-bash": "[zsh]",
        "macos": "[macos]",
        "safety": "[safety]",
    }
)
NO_CURATED_CARD: Final = "No curated card yet. See Manual (5)."
NO_SUMMARY: Final = "no summary"
NO_EXAMPLES: Final = "No examples for this command."
NO_SUBCOMMANDS: Final = "No subcommands for this command."
NO_RELATED: Final = "No related commands."
CRUMB_SEPARATOR: Final = " › "  # noqa: RUF001 - the breadcrumb glyph of UX.md §3.2

_ROOT_LABEL: Final = "search"
_CURATED_BADGE: Final = "[curated]"
_SEPARATOR: Final = " · "
_MUTED: Final = "muted"
_TAB_LISTS: Final[Mapping[str, str]] = MappingProxyType(
    {"overview": "#overview-examples", "examples": "#examples-list"}
)
_TAB_CONTENT: Final[Mapping[str, str]] = MappingProxyType(
    {
        "overview": "#overview-examples",
        "examples": "#examples-list",
        "subcommands": "#subcommand-list",
        "related": "#related-list",
        "manual": "#manual-view",
    }
)
_OVERVIEW_EXAMPLES: Final = 3


def is_own_card(card: Card) -> bool:
    """Return True when the card is the page of its entry, not a synthesized subcommand.

    ``tar`` (``("tar",)``) and ``zcat`` opening ``gzip`` (``("gzip",)``) are their own page;
    ``git commit`` on the entry ``git-commit`` is too; ``git status`` on the entry ``git`` is not.
    """
    return "-".join(card.breadcrumb) == card.entry.name


def crumb_labels(trail: Sequence[Card]) -> list[str]:
    """Return the breadcrumb labels: ``search`` and then one label per card of the trail."""
    return [_ROOT_LABEL, *(" ".join(card.breadcrumb) for card in trail)]


def facts_line(card: Card) -> str:
    """Return the facts of the entry: kind, origin, section, path, and a missing manual."""
    entry = card.entry
    facts = [entry.kind.value, entry.origin.value]
    if entry.section:
        facts.append(f"section {entry.section}")
    if entry.path:
        facts.append(entry.path)
    if not card.sections:
        facts.append("no manual entry")
    return _SEPARATOR.join(facts)


def _ordered_notes(notes: Sequence[Note]) -> list[Note]:
    """Order notes by `NOTE_ORDER`, keeping the index order inside a kind."""
    return [note for kind in NOTE_ORDER for note in notes if note.kind == kind]


def _notes_text(notes: Sequence[Note]) -> Text:
    """Build one line per note (wrapped, never cropped): the label in secondary, then the text."""
    lines = []
    for note in _ordered_notes(notes):
        line = Text()
        line.append(NOTE_LABELS[note.kind] + " ", STYLE_SECONDARY)
        line.append(" ".join(note.text.split()))
        lines.append(line)
    return Text("\n").join(lines)


def _explain_text(card: Card) -> tuple[str, bool]:
    """Return the explanation to show and whether it is muted; empty text means hidden."""
    if card.explain:
        return card.explain, False
    if not is_own_card(card):
        return f"Subcommand of {card.entry.name}. See Manual (5).", True
    if not card.entry.curated:
        return NO_CURATED_CARD, True
    return "", False


class Crumb(Static):
    """One breadcrumb item; clicking a non-current item posts `Crumb.Selected(index)`."""

    class Selected(Message):
        """A crumb was clicked: 0 is "search", k the k-th card of the trail (1-based)."""

        def __init__(self, index: int) -> None:
            super().__init__()
            self.index = index

    def __init__(self, label: str, index: int, *, current: bool) -> None:
        """Create a crumb.

        Args:
            label: Text of the crumb.
            index: Position in the breadcrumb, 0 for "search".
            current: Whether the crumb is the card on screen (not clickable).
        """
        super().__init__(label, classes="crumb -current" if current else "crumb", markup=False)
        self._index = index
        self._current = current

    def on_click(self, event: events.Click) -> None:
        event.stop()
        if not self._current:
            self.post_message(self.Selected(self._index))


class CardView(Vertical):
    """A card: box title, breadcrumb, lead line and the five tabs.

    It only renders the `Card` it is given and never queries the index. The man page text of the
    Manual tab is built only when that tab becomes active. Enter on a subcommand or a related
    command posts `SubcommandList.Opened` / `RelatedList.Opened`; the screen opens it. `c` asks
    the screen to copy the selected example (`CopyRequested`); the view never touches the
    clipboard itself.
    """

    can_focus = True

    BINDINGS: ClassVar[list[BindingType]] = [
        Binding("1", "show_tab('overview')", "tabs", key_display="1-5"),
        Binding("2", "show_tab('examples')", "Examples", show=False),
        Binding("3", "show_tab('subcommands')", "Subcommands", show=False),
        Binding("4", "show_tab('related')", "Related", show=False),
        Binding("5", "show_tab('manual')", "Manual", show=False),
        Binding("h,left", "previous_tab", "Previous tab", show=False),
        Binding("l,right", "next_tab", "Next tab", show=False),
        Binding("m", "show_tab('manual')", "manual"),
        Binding("c", "copy_example", "copy"),
        Binding("pageup", "scroll_overview('page_up')", "Page up", show=False),
        Binding("pagedown", "scroll_overview('page_down')", "Page down", show=False),
        Binding("home,g", "scroll_overview('home')", "Top", show=False),
        Binding("end,G", "scroll_overview('end')", "Bottom", show=False),
    ]

    def __init__(
        self, *, breadcrumb: bool = True, id: str | None = None, classes: str | None = None
    ) -> None:
        """Create an empty view; call `show` to fill it.

        Args:
            breadcrumb: Show the breadcrumb row (the live preview hides it).
            id: Optional widget id.
            classes: Optional CSS classes, added to `box`.
        """
        super().__init__(id=id, classes=f"box {classes}" if classes else "box")
        self._breadcrumb = breadcrumb
        self._card: Card | None = None

    def compose(self) -> ComposeResult:
        crumbs = Horizontal(id="crumbs")
        crumbs.display = self._breadcrumb
        yield crumbs
        yield Static(id="lead", markup=False)
        with TabbedContent(id="tabs"):
            for tab, title in zip(TAB_IDS, TAB_TITLES, strict=True):
                with TabPane(title, id=tab):
                    if tab == "overview":
                        yield from self._compose_overview()
                    elif tab == "examples":
                        yield ExampleList(id="examples-list")
                        yield Static(NO_EXAMPLES, id="no-examples", classes=_MUTED, markup=False)
                    elif tab == "subcommands":
                        yield SubcommandList(id="subcommand-list")
                        yield Static(
                            NO_SUBCOMMANDS, id="no-subcommands", classes=_MUTED, markup=False
                        )
                    elif tab == "related":
                        yield RelatedList(id="related-list")
                        yield Static(NO_RELATED, id="no-related", classes=_MUTED, markup=False)
                    elif tab == "manual":
                        yield ManualView(id="manual-view")
                        yield Static(NO_MANUAL, id="no-manual", classes=_MUTED, markup=False)

    def _compose_overview(self) -> ComposeResult:
        with VerticalScroll(id="overview-body"):
            yield Static(id="explain", markup=False)
            yield OverviewExampleList(limit=_OVERVIEW_EXAMPLES, id="overview-examples")
            yield Static(id="notes", markup=False)
            yield Static(id="facts", classes=_MUTED, markup=False)
            yield Static(id="related-line", classes=_MUTED, markup=False)

    @property
    def card(self) -> Card | None:
        """The card shown, or None before the first `show`."""
        return self._card

    @property
    def active_tab(self) -> str:
        """The id of the active tab, one of `TAB_IDS`."""
        return self.query_one(TabbedContent).active

    @property
    def selected_example(self) -> Example | None:
        """The selected example of the active tab's list; None on other tabs or without examples."""
        shown = self._active_list()
        return None if shown is None else shown.selected

    def focus_content(self) -> None:
        """Focus the content widget of the active tab, or the view itself when it shows none.

        The focus moves now (`Screen.set_focus`), not on a later message, so a key pressed
        right after a tab switch already reaches the new tab's content.
        """
        target = self._content_widget()
        self.screen.set_focus(target if target is not None else self, scroll_visible=False)

    def select_tab(self, tab: str) -> None:
        """Make `tab` the active tab.

        Raises:
            ValueError: If `tab` is not in `TAB_IDS`.
        """
        if tab not in TAB_IDS:
            raise ValueError(f"unknown tab {tab!r}, expected one of {TAB_IDS}")
        owned = self._owns_focus()
        self.query_one(TabbedContent).active = tab
        self._load_manual()
        if owned:
            self.focus_content()

    def show(self, card: Card, trail: Sequence[Card] = ()) -> None:
        """Show `card` on the Overview tab; `trail` is the history up to and including it."""
        self._card = card
        self.border_title = Content(" ".join(card.breadcrumb))
        curated = is_own_card(card) and card.entry.curated
        self.border_subtitle = Content(_CURATED_BADGE if curated else "")
        self._show_crumbs(trail)
        self._show_lead(card)
        self._show_overview(card)
        self._show_examples(card)
        self._show_subcommands(card)
        self._show_related(card)
        self._show_manual(card)
        self.select_tab("overview")

    def action_show_tab(self, tab: str) -> None:
        self.select_tab(tab)

    def action_copy_example(self) -> None:
        self.post_message(CopyRequested(self.selected_example))

    def action_scroll_overview(self, where: str) -> None:
        """Scroll the Overview body: `page_up`, `page_down`, `home` or `end`."""
        if self.active_tab != "overview":
            return
        body = self.query_one("#overview-body", VerticalScroll)
        scroll = {
            "page_up": body.scroll_page_up,
            "page_down": body.scroll_page_down,
            "home": body.scroll_home,
            "end": body.scroll_end,
        }[where]
        scroll(animate=False)

    @on(TabbedContent.TabActivated)
    def _tab_activated(self) -> None:
        """Build the manual text when its tab opens; move the focus to the new tab's content.

        The focus stays where it is when it sits elsewhere (the search box).
        """
        self._load_manual()
        if self._owns_focus():
            self.focus_content()

    def _load_manual(self) -> None:
        """Build the manual lines when the Manual tab is active and the card has sections."""
        if self.active_tab == "manual" and self._card is not None and self._card.sections:
            self.query_one(ManualView).load()

    def _owns_focus(self) -> bool:
        """Whether the focus is in this view: only then may the view move it."""
        focused = self.screen.focused
        return focused is not None and (focused is self or self in focused.ancestors)

    def _content_widget(self) -> Widget | None:
        """The widget of the active tab that takes the focus; None when it is hidden or absent."""
        selector = _TAB_CONTENT.get(self.active_tab)
        if selector is None:
            return None
        widget = self.query_one(selector)
        return widget if widget.display else None

    def _active_list(self) -> ExampleList | None:
        selector = _TAB_LISTS.get(self.active_tab)
        return None if selector is None else self.query_one(selector, ExampleList)

    def action_next_tab(self) -> None:
        self._move_tab(1)

    def action_previous_tab(self) -> None:
        self._move_tab(-1)

    def _move_tab(self, step: int) -> None:
        """Select the tab `step` places away, wrapping around."""
        index = TAB_IDS.index(self.active_tab)
        self.select_tab(TAB_IDS[(index + step) % len(TAB_IDS)])

    def _show_crumbs(self, trail: Sequence[Card]) -> None:
        """Rebuild the breadcrumb row: separated crumbs, the last one is the current card."""
        labels = crumb_labels(trail)
        row = self.query_one("#crumbs", Horizontal)
        row.remove_children()
        widgets: list[Static] = []
        for index, label in enumerate(labels):
            if index:
                widgets.append(Static(CRUMB_SEPARATOR, classes="crumb-sep", markup=False))
            widgets.append(Crumb(label, index, current=index == len(labels) - 1))
        row.mount(*widgets)

    def _show_lead(self, card: Card) -> None:
        lead = self.query_one("#lead", Static)
        lead.update(card.summary or NO_SUMMARY)
        lead.set_class(not card.summary, _MUTED)

    def _show_overview(self, card: Card) -> None:
        """Update the Overview parts in place; hide the ones that have nothing to show."""
        explain, muted = _explain_text(card)
        part = self.query_one("#explain", Static)
        part.update(explain)
        part.display = bool(explain)
        part.set_class(muted, _MUTED)
        notes = self.query_one("#notes", Static)
        notes.update(_notes_text(card.notes))
        notes.display = bool(card.notes)
        self.query_one("#facts", Static).update(facts_line(card))
        related = self.query_one("#related-line", Static)
        related.update("Related: " + _SEPARATOR.join(card.related))
        related.display = bool(card.related)

    def _show_examples(self, card: Card) -> None:
        """Fill the top-3 block and the Examples tab; show the empty text when there are none."""
        has_examples = bool(card.examples)
        for selector in _TAB_LISTS.values():
            shown = self.query_one(selector, ExampleList)
            shown.show(card.examples)
            shown.display = has_examples
        self.query_one("#no-examples").display = not has_examples

    def _show_subcommands(self, card: Card) -> None:
        """Fill the Subcommands tab; show the empty text when the card has none."""
        shown = self.query_one(SubcommandList)
        shown.show(card.subcommands)
        shown.display = bool(card.subcommands)
        self.query_one("#no-subcommands").display = not card.subcommands

    def _show_related(self, card: Card) -> None:
        """Fill the Related tab; show the empty text when the card has none."""
        shown = self.query_one(RelatedList)
        shown.show(card.related)
        shown.display = bool(card.related)
        self.query_one("#no-related").display = not card.related

    def _show_manual(self, card: Card) -> None:
        """Hand the sections to the Manual tab without building them (lazy, see `_load_manual`)."""
        shown = self.query_one(ManualView)
        shown.show(card.sections)
        shown.display = bool(card.sections)
        self.query_one("#no-manual").display = not card.sections
