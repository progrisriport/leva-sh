"""Show a `Card`: box title, breadcrumb, lead line, five tabs and the Overview tab (UX.md §3.2)."""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from types import MappingProxyType
from typing import ClassVar, Final

from rich.text import Text
from textual import events
from textual.app import ComposeResult
from textual.binding import Binding, BindingType
from textual.containers import Horizontal, Vertical, VerticalScroll
from textual.content import Content
from textual.message import Message
from textual.widgets import Static, TabbedContent, TabPane

from leva.library import Card
from leva.model import Note
from leva.tui.theme import STYLE_SECONDARY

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
CRUMB_SEPARATOR: Final = " › "  # noqa: RUF001 - the breadcrumb glyph of UX.md §3.2

_ROOT_LABEL: Final = "search"
_CURATED_BADGE: Final = "[curated]"
_SEPARATOR: Final = " · "
_MUTED: Final = "muted"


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

    It only renders the `Card` it is given and never queries the index. The Examples,
    Subcommands, Related and Manual panes are empty here; later tasks fill them.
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

    def _compose_overview(self) -> ComposeResult:
        with VerticalScroll(id="overview-body"):
            yield Static(id="explain", markup=False)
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

    def select_tab(self, tab: str) -> None:
        """Make `tab` the active tab.

        Raises:
            ValueError: If `tab` is not in `TAB_IDS`.
        """
        if tab not in TAB_IDS:
            raise ValueError(f"unknown tab {tab!r}, expected one of {TAB_IDS}")
        self.query_one(TabbedContent).active = tab

    def show(self, card: Card, trail: Sequence[Card] = ()) -> None:
        """Show `card` on the Overview tab; `trail` is the history up to and including it."""
        self._card = card
        self.border_title = Content(" ".join(card.breadcrumb))
        curated = is_own_card(card) and card.entry.curated
        self.border_subtitle = Content(_CURATED_BADGE if curated else "")
        self._show_crumbs(trail)
        self._show_lead(card)
        self._show_overview(card)
        self.select_tab("overview")

    def action_show_tab(self, tab: str) -> None:
        self.select_tab(tab)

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
