"""CardView, CardScreen and the SearchScreen preview: overview, tabs, history, crumbs."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import replace
from typing import cast

import pytest
from textual.app import ComposeResult
from textual.content import Content
from textual.widgets import Static, Tab, TabbedContent, Tabs

from leva.clipboard import FakeClipboard
from leva.library import Card, Library
from leva.model import Entry, Kind, Note, Origin, Section
from leva.tui.screens import CardScreen, LevaScreen, SearchScreen
from leva.tui.widgets import (
    CRUMB_SEPARATOR,
    NOT_EXPLAINED,
    ONLY_INSTALLED,
    OPEN_FOR_MANUAL,
    TAB_IDS,
    TAB_TITLES,
    CardView,
    Crumb,
    FooterBar,
    ResultList,
    crumb_labels,
    facts_line,
    is_own_card,
)
from tests.support.tui import MEDIUM, WIDE, HostApp, type_text


def opened(library: Library, name: str) -> Card:
    card = library.open(name)
    assert card is not None
    return card


def card_app(library: Library, card: Card) -> HostApp:
    return HostApp(lambda: CardScreen(library, card, FakeClipboard(), status_duration=0))


def view_of(app: HostApp) -> CardView:
    return app.screen.query_one(CardView)


def text_of(app_or_view: HostApp | CardView, selector: str) -> str:
    root = app_or_view.screen if isinstance(app_or_view, HostApp) else app_or_view
    return str(root.query_one(selector, Static).content)


def subtitle_of(view: CardView) -> str:
    """The box subtitle as shown (Textual returns it as markup, with `[` escaped)."""
    return Content.from_markup(view.border_subtitle or "").plain


def crumb_texts(app: HostApp) -> list[str]:
    return [str(crumb.content) for crumb in app.screen.query(Crumb)]


def make_entry(
    name: str = "demo",
    *,
    curated: bool = True,
    summary: str = "does a thing",
    kind: Kind = Kind.EXECUTABLE,
) -> Entry:
    return Entry(
        id=1,
        name=name,
        section="1",
        kind=kind,
        origin=Origin.MACOS,
        summary=summary,
        path=None,
        has_man=True,
        curated=curated,
    )


def make_card(entry: Entry, *, notes: tuple[Note, ...] = (), related: tuple[str, ...] = ()) -> Card:
    return Card(
        entry=entry,
        explain="",
        notes=notes,
        examples=(),
        subcommands=(),
        related=related,
        sections=(),
        breadcrumb=(entry.name,),
        summary=entry.summary,
    )


class _BareScreen(LevaScreen):
    """Hosts a bare `CardView` showing `card`, without a library."""

    def __init__(self, card: Card) -> None:
        super().__init__(status_duration=0)
        self._card = card

    def compose_body(self) -> ComposeResult:
        yield CardView()

    def on_mount(self) -> None:
        self.query_one(CardView).show(self._card)


# --- helpers ----------------------------------------------------------------------------------


def test_is_own_card_for_pages_aliases_and_synthesized_cards(library: Library) -> None:
    git = opened(library, "git")
    commit = opened(library, "git commit")
    status = opened(library, "git status")
    gzip_via_alias = opened(library, "zcat")

    assert is_own_card(opened(library, "tar")) is True
    assert is_own_card(gzip_via_alias) is True
    assert is_own_card(git) is True
    assert is_own_card(commit) is True
    assert is_own_card(status) is False


def test_crumb_labels_start_with_search_then_one_label_per_card(library: Library) -> None:
    git = opened(library, "git")
    commit = opened(library, "git commit")

    assert crumb_labels([git, commit]) == ["search", "git", "git commit"]
    assert crumb_labels([]) == ["search"]


def test_facts_line_joins_kind_origin_section_and_path(library: Library) -> None:
    tar = opened(library, "tar")
    bat = opened(library, "bat")

    tar_line = facts_line(tar)
    assert tar_line.startswith("executable · macos · section 1")
    assert "no manual entry" not in tar_line
    bat_line = facts_line(bat)
    assert "no manual entry" in bat_line
    assert "section" not in bat_line
    assert bat_line.startswith("executable · homebrew")


# --- overview ---------------------------------------------------------------------------------


async def test_overview_of_a_curated_command(library: Library) -> None:
    card = opened(library, "tar")
    app = card_app(library, card)
    async with app.run_test(size=MEDIUM) as pilot:
        await pilot.pause()
        view = view_of(app)

        assert view.border_title == "tar"
        assert subtitle_of(view) == "[curated]"
        assert text_of(app, "#lead") == card.summary == "pack and unpack archive files"
        assert text_of(app, "#explain") == card.explain
        assert card.explain != ""
        notes = text_of(app, "#notes").splitlines()
        assert len(notes) == 1
        assert notes[0].startswith("[macos] ")
        assert text_of(app, "#facts") == facts_line(card)
        assert text_of(app, "#related-line") == "Related: gzip · zip · unzip"
        assert view.card is card


async def test_uncurated_command_with_a_manual_points_to_it(library: Library) -> None:
    app = card_app(library, opened(library, "cat"))
    async with app.run_test(size=MEDIUM) as pilot:
        await pilot.pause()

        assert text_of(app, "#explain") == NOT_EXPLAINED
        assert subtitle_of(view_of(app)) == ""


async def test_command_without_summary_notes_or_related(library: Library) -> None:
    app = card_app(library, opened(library, "bat"))
    async with app.run_test(size=MEDIUM) as pilot:
        await pilot.pause()

        assert app.screen.query_one("#lead").display is False
        assert app.screen.query_one("#related-line").display is False
        assert app.screen.query_one("#notes").display is False


async def test_synthesized_subcommand_card_is_not_marked_curated(library: Library) -> None:
    card = opened(library, "git status")
    app = card_app(library, card)
    async with app.run_test(size=MEDIUM) as pilot:
        await pilot.pause()
        view = view_of(app)

        assert view.border_title == "git status"
        assert text_of(app, "#lead") == "show the working tree state"
        assert text_of(app, "#explain") == "Subcommand of git."
        assert subtitle_of(view) == ""


async def test_subcommand_card_with_a_manual_points_to_its_tab() -> None:
    entry = make_entry()
    card = replace(
        make_card(entry),
        breadcrumb=(entry.name, "sub"),
        sections=(Section("DESCRIPTION", "does the thing", 0),),
    )
    app = HostApp(lambda: _BareScreen(card))
    async with app.run_test(size=MEDIUM) as pilot:
        await pilot.pause()

        assert text_of(app, "#explain") == f"Subcommand of {entry.name}. The manual is in tab 5."


async def test_subcommand_card_without_a_manual_does_not_point_to_the_hidden_tab() -> None:
    entry = make_entry()
    card = replace(make_card(entry), breadcrumb=(entry.name, "sub"))
    app = HostApp(lambda: _BareScreen(card))
    async with app.run_test(size=MEDIUM) as pilot:
        await pilot.pause()

        assert text_of(app, "#explain") == f"Subcommand of {entry.name}."
        assert (
            app.screen.query_one(CardView).query_one(TabbedContent).get_tab("manual").display
            is False
        )


async def test_explain_is_hidden_for_an_own_curated_card_without_text() -> None:
    card = make_card(make_entry(curated=True))
    app = HostApp(lambda: _BareScreen(card))
    async with app.run_test(size=MEDIUM) as pilot:
        await pilot.pause()

        assert app.screen.query_one("#explain").display is False


async def test_notes_follow_the_kind_order(library: Library) -> None:
    card = make_card(
        make_entry(),
        notes=(
            Note("safety", "s1"),
            Note("bsd-gnu", "b1"),
            Note("macos", "m1"),
            Note("bsd-gnu", "b2"),
        ),
    )
    app = HostApp(lambda: _BareScreen(card))
    async with app.run_test(size=MEDIUM) as pilot:
        await pilot.pause()

        assert text_of(app, "#notes").splitlines() == [
            "[bsd] b1",
            "[bsd] b2",
            "[macos] m1",
            "[safety] s1",
        ]


async def test_a_long_note_wraps_instead_of_being_cropped() -> None:
    long_text = " ".join(["word"] * 60)
    card = make_card(make_entry(), notes=(Note("macos", long_text),))
    app = HostApp(lambda: _BareScreen(card))
    async with app.run_test(size=MEDIUM) as pilot:
        await pilot.pause()

        notes = app.screen.query_one("#notes", Static)
        shown = "".join(strip.text for strip in notes.render_lines(notes.region.reset_offset))
        assert notes.size.height >= 4
        assert shown.count("word") == 60
        assert "…" not in shown


# --- tabs -------------------------------------------------------------------------------------


async def test_tabs_have_the_five_titles_in_order(library: Library) -> None:
    app = card_app(library, opened(library, "tar"))
    async with app.run_test(size=MEDIUM) as pilot:
        await pilot.pause()

        tabs = app.screen.query_one(Tabs)
        titles = [str(tab.label) for tab in tabs.query("Tab")]
        assert titles == list(TAB_TITLES)
        assert TAB_IDS == ("overview", "examples", "subcommands", "related", "manual")
        assert view_of(app).active_tab == "overview"


async def test_number_keys_select_the_tabs_by_their_number(library: Library) -> None:
    app = card_app(library, opened(library, "tar"))
    async with app.run_test(size=MEDIUM) as pilot:
        for key, tab in (("2", "examples"), ("4", "related"), ("5", "manual"), ("1", "overview")):
            await pilot.press(key)
            await pilot.pause()
            assert view_of(app).active_tab == tab


@pytest.mark.parametrize(("forward", "backward"), [("l", "h"), ("right", "left")])
async def test_next_and_previous_tab_wrap_around(
    library: Library, forward: str, backward: str
) -> None:
    app = card_app(library, opened(library, "tar"))
    async with app.run_test(size=MEDIUM) as pilot:
        await pilot.press(forward)
        await pilot.pause()
        assert view_of(app).active_tab == "examples"

        await pilot.press("5")
        await pilot.press(forward)
        await pilot.pause()
        assert view_of(app).active_tab == "overview"

        await pilot.press(backward)
        await pilot.pause()
        assert view_of(app).active_tab == "manual"


async def test_m_selects_the_manual_tab(library: Library) -> None:
    app = card_app(library, opened(library, "tar"))
    async with app.run_test(size=MEDIUM) as pilot:
        await pilot.press("m")
        await pilot.pause()

        assert view_of(app).active_tab == "manual"


async def test_click_on_a_tab_selects_it(library: Library) -> None:
    app = card_app(library, opened(library, "tar"))
    async with app.run_test(size=MEDIUM) as pilot:
        await pilot.pause()
        await pilot.click(list(app.screen.query(Tab))[1])
        await pilot.pause()

        assert view_of(app).active_tab == "examples"
        assert app.screen.query_one(TabbedContent).active == "examples"


async def test_select_tab_rejects_an_unknown_id(library: Library) -> None:
    app = card_app(library, opened(library, "tar"))
    async with app.run_test(size=MEDIUM) as pilot:
        await pilot.pause()

        with pytest.raises(ValueError, match="nope"):
            view_of(app).select_tab("nope")


async def test_show_switches_back_to_the_overview(library: Library) -> None:
    app = card_app(library, opened(library, "tar"))
    async with app.run_test(size=MEDIUM) as pilot:
        await pilot.press("4")
        await pilot.pause()
        other = opened(library, "cat")

        view_of(app).show(other)
        await pilot.pause()

        assert view_of(app).active_tab == "overview"
        assert view_of(app).card is other


async def test_a_card_hides_its_empty_tabs_and_ignores_their_keys() -> None:
    app = HostApp(lambda: _BareScreen(make_card(make_entry(), related=("other",))))
    async with app.run_test(size=MEDIUM) as pilot:
        await pilot.pause()
        shown = [str(tab.label) for tab in app.screen.query(Tab) if tab.display]
        assert shown == ["1 Overview", "4 Related"]

        for key in ("2", "3", "5", "m"):
            await pilot.press(key)
            await pilot.pause()
            assert view_of(app).active_tab == "overview"

        await pilot.press("l")
        await pilot.pause()
        assert view_of(app).active_tab == "related"
        await pilot.press("l")
        await pilot.pause()
        assert view_of(app).active_tab == "overview"


async def test_a_card_without_the_active_tab_falls_back_to_overview_and_keys_still_work(
    library: Library,
) -> None:
    bare = make_card(make_entry(), related=("other",))
    app = card_app(library, opened(library, "tar"))
    async with app.run_test(size=MEDIUM) as pilot:
        await pilot.press("5")
        await pilot.pause()
        assert view_of(app).active_tab == "manual"

        view_of(app).show(bare)
        await pilot.pause()
        assert view_of(app).active_tab == "overview"

        for key, tab in (("h", "related"), ("h", "overview"), ("l", "related")):
            await pilot.press(key)
            await pilot.pause()
            assert view_of(app).active_tab == tab


async def test_hidden_tabs_come_back_with_the_next_card(library: Library) -> None:
    app = card_app(library, opened(library, "cat"))
    async with app.run_test(size=MEDIUM) as pilot:
        await pilot.pause()
        view_of(app).show(opened(library, "tar"))
        await pilot.pause()

        hidden = [tab.id for tab in app.screen.query(Tab) if not tab.display]
        assert len(hidden) == sum(
            not part
            for part in (
                opened(library, "tar").examples,
                opened(library, "tar").subcommands,
                opened(library, "tar").related,
                opened(library, "tar").sections,
            )
        )


async def test_an_entry_with_nothing_but_its_name_says_so() -> None:
    card = make_card(make_entry(curated=False, summary=""))
    app = HostApp(lambda: _BareScreen(card))
    async with app.run_test(size=MEDIUM) as pilot:
        await pilot.pause()

        assert text_of(app, "#explain") == ONLY_INSTALLED
        assert [str(tab.label) for tab in app.screen.query(Tab) if tab.display] == ["1 Overview"]


# --- history ----------------------------------------------------------------------------------


async def test_breadcrumb_back_and_forward_walk_the_trail(library: Library) -> None:
    opened(library, "git")
    commit = opened(library, "git commit")
    app = card_app(library, commit)
    async with app.run_test(size=MEDIUM) as pilot:
        await pilot.pause()
        assert crumb_texts(app) == ["search", "git", "git commit"]
        assert [str(sep.content) for sep in app.screen.query(".crumb-sep")] == [CRUMB_SEPARATOR] * 2

        await pilot.press("backspace")
        await pilot.pause()
        assert view_of(app).border_title == "git"
        assert crumb_texts(app) == ["search", "git"]

        await pilot.press("alt+right")
        await pilot.pause()
        assert view_of(app).border_title == "git commit"
        assert crumb_texts(app) == ["search", "git", "git commit"]

        await pilot.press("alt+left")
        await pilot.pause()
        assert view_of(app).border_title == "git"


async def test_forward_at_the_newest_card_does_nothing(library: Library) -> None:
    app = card_app(library, opened(library, "tar"))
    async with app.run_test(size=MEDIUM) as pilot:
        await pilot.press("alt+right")
        await pilot.pause()

        assert view_of(app).border_title == "tar"
        assert isinstance(app.screen, CardScreen)


async def test_back_at_the_oldest_card_leaves_the_screen(library: Library) -> None:
    app = card_app(library, opened(library, "tar"))
    async with app.run_test(size=MEDIUM) as pilot:
        await pilot.pause()
        assert isinstance(app.screen, CardScreen)

        await pilot.press("backspace")
        await pilot.pause()

        assert not any(isinstance(screen, CardScreen) for screen in app.screen_stack)


async def test_click_on_an_earlier_crumb_goes_back_to_that_card(library: Library) -> None:
    opened(library, "git")
    app = card_app(library, opened(library, "git commit"))
    async with app.run_test(size=MEDIUM) as pilot:
        await pilot.pause()

        await pilot.click(_crumb(app, 1))
        await pilot.pause()

        assert view_of(app).border_title == "git"
        assert crumb_texts(app) == ["search", "git"]
        assert library.trail()[-1].entry.name == "git"


async def test_click_on_search_crumb_leaves_the_screen(library: Library) -> None:
    opened(library, "git")
    app = card_app(library, opened(library, "git commit"))
    async with app.run_test(size=MEDIUM) as pilot:
        await pilot.pause()

        await pilot.click(_crumb(app, 0))
        await pilot.pause()

        assert not any(isinstance(screen, CardScreen) for screen in app.screen_stack)


async def test_click_on_the_current_crumb_does_nothing(library: Library) -> None:
    opened(library, "git")
    app = card_app(library, opened(library, "git commit"))
    async with app.run_test(size=MEDIUM) as pilot:
        await pilot.pause()

        await pilot.click(_crumb(app, 2))
        await pilot.pause()

        assert isinstance(app.screen, CardScreen)
        assert view_of(app).border_title == "git commit"
        assert len(library.trail()) == 2


async def test_escape_leaves_the_screen(library: Library) -> None:
    app = card_app(library, opened(library, "tar"))
    async with app.run_test(size=MEDIUM) as pilot:
        await pilot.pause()

        await pilot.press("escape")
        await pilot.pause()

        assert not any(isinstance(screen, CardScreen) for screen in app.screen_stack)


async def test_footer_lists_back_tabs_and_manual(library: Library) -> None:
    app = card_app(library, opened(library, "tar"))
    async with app.run_test(size=MEDIUM) as pilot:
        await pilot.pause()

        keys = app.screen.query_one(FooterBar).render().plain
        assert "Esc back" in keys
        assert "1-5 tabs" in keys
        assert "m manual" in keys


async def test_card_screen_exposes_its_current_card_and_focuses_the_example_list(
    library: Library,
) -> None:
    card = opened(library, "tar")
    app = card_app(library, card)
    async with app.run_test(size=MEDIUM) as pilot:
        await pilot.pause()

        assert cast(CardScreen, app.screen).card is card
        assert app.focused is app.screen.query_one("#overview-examples")


# --- preview in the search screen -------------------------------------------------------------


def search_app(library: Library) -> HostApp:
    return HostApp(lambda: SearchScreen(library, FakeClipboard(), debounce=0, status_duration=0))


def preview_of(app: HostApp) -> CardView:
    return app.screen.query_one("#preview", CardView)


async def test_preview_follows_the_highlighted_result_without_history(library: Library) -> None:
    app = search_app(library)
    async with app.run_test(size=WIDE) as pilot:
        await type_text(pilot, "compress a folder")
        await pilot.pause()

        preview = preview_of(app)
        assert preview.display is True
        assert preview.border_title == "tar"
        assert preview.query_one("#crumbs").display is False

        cast(SearchScreen, app.screen).set_query("file")
        await pilot.pause()
        second = app.screen.query_one("#results", ResultList).results[1].name
        await pilot.press("down")
        await pilot.pause()

        assert preview.border_title == second
        assert library.trail() == ()


async def test_preview_shows_only_the_lead_line_and_the_first_examples(library: Library) -> None:
    app = search_app(library)
    async with app.run_test(size=WIDE) as pilot:
        await type_text(pilot, "tar")
        await pilot.pause()

        preview = preview_of(app)
        assert preview.query_one("#lead").display is True
        assert preview.query_one("#overview-examples").display is True
        for hidden in ("#crumbs", "#explain", "#notes", "#facts", "#related-line"):
            assert preview.query_one(hidden).display is False
        assert preview.query_one(Tabs).display is False


async def test_preview_without_examples_points_to_the_manual(library: Library) -> None:
    app = search_app(library)
    async with app.run_test(size=WIDE) as pilot:
        await type_text(pilot, "cat")
        await pilot.pause()

        assert preview_of(app).border_title == "cat"
        assert str(preview_of(app).query_one("#explain", Static).content) == OPEN_FOR_MANUAL


async def test_tab_keys_do_nothing_in_the_preview(library: Library) -> None:
    app = search_app(library)
    async with app.run_test(size=WIDE) as pilot:
        await type_text(pilot, "tar")
        app.screen.query_one("#results").focus()
        await pilot.press("tab")
        await pilot.pause()

        for key in ("2", "5", "m", "l", "h"):
            await pilot.press(key)
            await pilot.pause()
            assert preview_of(app).active_tab == "overview"


async def test_tab_from_the_results_moves_the_focus_into_the_preview(library: Library) -> None:
    app = search_app(library)
    async with app.run_test(size=WIDE) as pilot:
        await type_text(pilot, "compress a folder")
        app.screen.query_one("#results").focus()
        await pilot.pause()

        await pilot.press("tab")
        await pilot.pause()

        focused = app.focused
        assert focused is not None
        assert focused is preview_of(app) or preview_of(app) in focused.ancestors


async def test_preview_is_hidden_below_the_wide_layout(library: Library) -> None:
    app = search_app(library)
    async with app.run_test(size=MEDIUM) as pilot:
        await type_text(pilot, "compress a folder")
        await pilot.pause()

        assert preview_of(app).display is False
        assert app.screen.query_one("#right").display is False

        await pilot.resize_terminal(*WIDE)
        await pilot.pause()

        assert preview_of(app).display is True
        assert preview_of(app).border_title == "tar"


async def test_preview_is_hidden_for_the_home_and_no_match_states(library: Library) -> None:
    app = search_app(library)
    async with app.run_test(size=WIDE) as pilot:
        await type_text(pilot, "compress a folder")
        await pilot.pause()
        assert preview_of(app).display is True

        cast(SearchScreen, app.screen).set_query("")
        await pilot.pause()
        assert preview_of(app).display is False
        assert app.screen.query_one("#start").display is True

        cast(SearchScreen, app.screen).set_query("zzzzqx")
        await pilot.pause()
        assert preview_of(app).display is False


async def test_preview_does_not_query_the_index_when_not_wide(
    library: Library, monkeypatch: pytest.MonkeyPatch
) -> None:
    calls: list[int] = []
    original: Callable[[int], Card | None] = library.card

    def spy(entry_id: int) -> Card | None:
        calls.append(entry_id)
        return original(entry_id)

    monkeypatch.setattr(library, "card", spy)
    app = search_app(library)
    async with app.run_test(size=MEDIUM) as pilot:
        await type_text(pilot, "compress a folder")
        await pilot.press("down")
        await pilot.pause()

        assert calls == []


async def test_preview_error_is_reported_and_hides_the_preview(library: Library) -> None:
    app = search_app(library)
    async with app.run_test(size=WIDE) as pilot:
        await type_text(pilot, "tar")
        await pilot.pause()
        assert preview_of(app).display is True

        library.close()
        await pilot.press("down")
        await pilot.pause()

        status = cast(SearchScreen, app.screen).status
        assert status.tone == "error"
        assert status.message == "index unreadable: run leva --rebuild"
        assert preview_of(app).display is False


def _crumb(app: HostApp, index: int) -> Crumb:
    return list(app.screen.query(Crumb))[index]


@pytest.mark.parametrize("key", ["1", "3", "5"])
async def test_five_tabs_stay_whole_at_60_columns(library: Library, key: str) -> None:
    app = card_app(library, opened(library, "git"))
    async with app.run_test(size=(60, 12)) as pilot:
        await pilot.press(key)
        await pilot.pause()

        bar = app.screen.query_one(Tabs)
        shown = [tab for tab in app.screen.query(Tab) if tab.display]
        assert [str(tab.label) for tab in shown] == list(TAB_TITLES)
        assert all(bar.region.contains_region(tab.region) for tab in shown)


async def test_footer_has_no_tab_key_on_a_card_with_one_tab() -> None:
    app = HostApp(lambda: _BareScreen(make_card(make_entry())))
    async with app.run_test(size=MEDIUM) as pilot:
        await pilot.pause()

        keys = app.screen.query_one(FooterBar).render().plain
        assert "1-5 tabs" not in keys
        assert "c copy" in keys


async def test_footer_drops_the_manual_key_while_the_manual_is_shown(library: Library) -> None:
    app = card_app(library, opened(library, "tar"))
    async with app.run_test(size=MEDIUM) as pilot:
        footer = app.screen.query_one(FooterBar)
        await pilot.pause()
        assert "m manual" in footer.render().plain

        await pilot.press("5")
        await pilot.pause()
        assert "m manual" not in footer.render().plain
        assert "1-5 tabs" in footer.render().plain

        await pilot.press("1")
        await pilot.pause()
        assert "m manual" in footer.render().plain
