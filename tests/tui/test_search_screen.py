"""SearchScreen and ResultList: typing, ranking, navigation, opening, home and no-match states."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import replace
from typing import Any, cast

import pytest
from rich.text import Text
from textual.app import ComposeResult
from textual.widgets import Input, OptionList, Static

from leva.clipboard import FakeClipboard
from leva.library import Library, SearchResult
from leva.model import Kind, Origin
from leva.tui import layout, theme
from leva.tui.messages import OpenCard
from leva.tui.screens import LevaScreen, SearchScreen
from leva.tui.screens.search import (
    DEFAULT_DEBOUNCE,
    NO_MATCH_HINT,
    RECENT_LIMIT,
    TRY_QUERIES,
)
from leva.tui.widgets import FooterBar, ResultList, more_label, result_prompt, result_tag
from leva.tui.widgets.result_list import NAME_COLUMN_MAX
from tests.support.tui import MEDIUM, WIDE, HostApp, type_text


def make_result(
    name: str,
    *,
    kind: Kind = Kind.EXECUTABLE,
    origin: Origin = Origin.MACOS,
    section: str | None = "1",
    summary: str = "does a thing",
    via: str | None = None,
    entry_id: int = 1,
) -> SearchResult:
    return SearchResult(
        entry_id=entry_id,
        name=name,
        section=section,
        kind=kind,
        origin=origin,
        summary=summary,
        score=1.0,
        why="name" if via is None else "intent",
        via=via,
    )


class StubTimer:
    """Stands in for a Textual timer: records whether it was stopped."""

    def __init__(self) -> None:
        self.stopped = False

    def stop(self) -> None:
        self.stopped = True


def make_app(library: Library, **options: Any) -> HostApp:
    options.setdefault("debounce", 0)
    options.setdefault("status_duration", 0)
    return HostApp(lambda: SearchScreen(library, FakeClipboard(), **options))


def screen_of(app: HostApp) -> SearchScreen:
    return cast(SearchScreen, app.screen)


def results_of(app: HostApp) -> ResultList:
    return app.screen.query_one("#results", ResultList)


def names_of(widget: ResultList) -> list[str]:
    return [result.name for result in widget.results]


# --- pure helpers ----------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("result", "tag"),
    [
        (make_result("echo", kind=Kind.BUILTIN, origin=Origin.ZSH, section=None), "[zsh builtin]"),
        (
            make_result("echo", kind=Kind.BUILTIN, origin=Origin.BASH, section=None),
            "[bash builtin]",
        ),
        (make_result("echo"), ""),
        (make_result("sync", section="8"), "[macos 8]"),
        (make_result("bat", origin=Origin.HOMEBREW, section=None), "[homebrew]"),
        (make_result("git-commit", kind=Kind.MANPAGE_ONLY), "(man)"),
        (make_result("intro", kind=Kind.MANPAGE_ONLY, section="8"), "(man 8)"),
    ],
)
def test_result_tag_names_origin_and_section(result: SearchResult, tag: str) -> None:
    assert result_tag(result) == tag


def span_texts(prompt: Text) -> dict[str, str]:
    return {prompt.plain[span.start : span.end]: str(span.style) for span in prompt.spans}


def test_result_prompt_pads_the_name_and_styles_tag_and_summary_secondary() -> None:
    prompt = result_prompt(make_result("ls", origin=Origin.HOMEBREW, summary="list folders"), 6)

    assert prompt.plain == "ls      [homebrew]  list folders"
    assert span_texts(prompt) == {
        "[homebrew]": str(theme.STYLE_SECONDARY),
        "list folders": str(theme.STYLE_SECONDARY),
    }
    assert all(span.start >= len("ls     ") for span in prompt.spans)


def test_result_prompt_shows_the_matched_intent_on_a_second_line() -> None:
    result = make_result("tar", via="compress a folder")

    prompt = result_prompt(result, 3)

    assert prompt.plain.split("\n")[1] == "  via: compress a folder"
    assert result_prompt(result, 3, show_via=False).plain.count("\n") == 0


def test_result_prompt_without_summary_has_no_trailing_gap() -> None:
    prompt = result_prompt(make_result("bat", origin=Origin.HOMEBREW, summary=""), 3)

    assert prompt.plain == "bat  [homebrew]"


def test_result_prompt_of_an_ordinary_macos_command_has_no_tag() -> None:
    assert result_prompt(make_result("ls", summary="list folders"), 2).plain == "ls  list folders"


def test_result_prompt_never_wraps() -> None:
    prompt = result_prompt(make_result("ls", summary="word " * 80), 2)

    assert prompt.no_wrap is True
    assert prompt.overflow == "ellipsis"


def test_is_wide_starts_at_one_hundred_columns() -> None:
    assert layout.is_wide(99) is False
    assert layout.is_wide(100) is True
    assert (layout.MIN_COLS, layout.MIN_ROWS, layout.WIDE_COLS) == (60, 12, 100)


# --- typing and results -----------------------------------------------------------------------


async def test_typing_a_query_shows_ranked_results_with_the_matched_intent(
    library: Library,
) -> None:
    app = make_app(library)
    async with app.run_test(size=MEDIUM) as pilot:
        await type_text(pilot, "compress a folder")
        await pilot.pause()

        results = results_of(app)
        assert results.display is True
        assert results.results[0].name == "tar"
        assert results.highlighted_result == results.results[0]
        assert results.highlighted_result is not None
        assert results.highlighted_result.via == "compress a folder"
        assert results.border_title == f"Results  {len(results.results)}"
        assert app.screen.query_one("#start").display is False
        assert screen_of(app).query_text == "compress a folder"


async def test_highlight_moves_with_arrows_while_the_input_has_focus(library: Library) -> None:
    app = make_app(library)
    async with app.run_test(size=MEDIUM) as pilot:
        await type_text(pilot, "echo")
        results = results_of(app)
        assert len(results.results) == 3
        assert app.focused is app.screen.query_one("#query")

        await pilot.press("down")
        assert results.highlighted == 1
        await pilot.press("up")
        assert results.highlighted == 0
        await pilot.press("pagedown")
        assert results.highlighted == len(results.results) - 1
        await pilot.press("pageup")
        assert results.highlighted == 0


async def test_vim_keys_move_the_highlight_when_the_list_has_focus(library: Library) -> None:
    app = make_app(library)
    async with app.run_test(size=MEDIUM) as pilot:
        screen_of(app).set_query("echo")
        results = results_of(app)
        results.focus()
        await pilot.pause()

        await pilot.press("j")
        assert results.highlighted == 1
        await pilot.press("k")
        assert results.highlighted == 0
        await pilot.press("G")
        assert results.highlighted == len(results.results) - 1
        await pilot.press("g")
        assert results.highlighted == 0
        assert screen_of(app).query_text == "echo"


async def test_moving_posts_the_result_under_the_cursor(library: Library) -> None:
    app = make_app(library)
    async with app.run_test(size=MEDIUM) as pilot:
        screen_of(app).set_query("echo")
        await pilot.pause()
        await pilot.press("down")
        await pilot.pause()

        moved = app.messages_of(ResultList.Moved)
        assert moved[-1].result == results_of(app).results[1]
        assert moved[-1].control is results_of(app)


# --- opening ----------------------------------------------------------------------------------


async def test_enter_in_the_input_opens_the_highlighted_row_by_entry_id(library: Library) -> None:
    app = make_app(library)
    async with app.run_test(size=MEDIUM) as pilot:
        await type_text(pilot, "echo")
        await pilot.press("down", "enter")
        await pilot.pause()

        second = results_of(app).results[1]
        opened = app.messages_of(OpenCard)
        assert len(opened) == 1
        assert opened[0].card.entry.id == second.entry_id
        assert opened[0].card.entry.origin is Origin.BASH
        assert len(library.trail()) == 1


async def test_enter_without_results_opens_nothing(library: Library) -> None:
    app = make_app(library)
    async with app.run_test(size=MEDIUM) as pilot:
        await pilot.press("enter")
        await type_text(pilot, "zzzzqx")
        await pilot.press("enter")
        await pilot.pause()

        assert app.messages_of(OpenCard) == []
        assert library.trail() == ()


async def test_click_on_a_row_opens_that_row(library: Library) -> None:
    app = make_app(library)
    async with app.run_test(size=MEDIUM) as pilot:
        screen_of(app).set_query("echo")
        await pilot.pause()

        await pilot.click("#results", offset=(2, 2))
        await pilot.pause()

        opened = app.messages_of(OpenCard)
        assert [message.card.entry.id for message in opened] == [
            results_of(app).results[1].entry_id
        ]


async def test_opening_an_unknown_entry_reports_an_error(
    library: Library, monkeypatch: pytest.MonkeyPatch
) -> None:
    app = make_app(library)
    async with app.run_test(size=MEDIUM) as pilot:
        monkeypatch.setattr(library, "open_result", lambda _entry_id: None)
        screen_of(app).set_query("ls")
        await pilot.press("enter")
        await pilot.pause()

        assert screen_of(app).status.message == "entry not found"
        assert screen_of(app).status.tone == "error"
        assert app.messages_of(OpenCard) == []
        assert screen_of(app).recent == ()


async def test_a_library_error_while_opening_becomes_a_status_line(library: Library) -> None:
    app = make_app(library)
    async with app.run_test(size=MEDIUM) as pilot:
        screen_of(app).set_query("ls")
        library.close()
        await pilot.press("enter")
        await pilot.pause()

        assert screen_of(app).status.message == "index unreadable: run leva --rebuild"
        assert app.messages_of(OpenCard) == []


# --- recent -----------------------------------------------------------------------------------


async def open_query(pilot: Any, screen: SearchScreen, query: str) -> None:
    screen.set_query(query)
    await pilot.press("enter")
    await pilot.pause()


async def test_recent_lists_opened_results_newest_first_without_duplicates(
    library: Library,
) -> None:
    app = make_app(library)
    async with app.run_test(size=MEDIUM) as pilot:
        screen = screen_of(app)
        await open_query(pilot, screen, "tar")
        await open_query(pilot, screen, "ps")
        screen.set_query("")
        await pilot.pause()

        recent = screen.query_one("#recent", ResultList)
        assert recent.display is True
        assert names_of(recent) == ["ps", "tar"]
        assert [result.name for result in screen.recent] == ["ps", "tar"]

        await open_query(pilot, screen, "tar")
        assert [result.name for result in screen.recent] == ["tar", "ps"]


async def test_selecting_a_recent_row_opens_it_again(library: Library) -> None:
    app = make_app(library)
    async with app.run_test(size=MEDIUM) as pilot:
        screen = screen_of(app)
        await open_query(pilot, screen, "tar")
        await open_query(pilot, screen, "ps")
        screen.set_query("")
        recent = screen.query_one("#recent", ResultList)
        recent.focus()
        await pilot.pause()

        await pilot.press("down", "enter")
        await pilot.pause()

        opened = app.messages_of(OpenCard)
        assert len(opened) == 3
        assert opened[-1].card.entry.name == "tar"
        assert [result.name for result in screen.recent] == ["tar", "ps"]


async def test_recent_keeps_only_the_newest_ten(library: Library) -> None:
    names = ["awk", "cat", "cp", "cut", "date", "du", "find", "grep", "gzip", "head", "kill"]
    expected = [library.search(name)[0].name for name in names]
    assert len(set(expected)) == len(names) == RECENT_LIMIT + 1
    app = make_app(library)
    async with app.run_test(size=MEDIUM) as pilot:
        screen = screen_of(app)
        for name in names:
            await open_query(pilot, screen, name)

        assert [result.name for result in screen.recent] == expected[:0:-1]
        assert len(screen.recent) == RECENT_LIMIT


# --- home and no-match states -----------------------------------------------------------------


async def test_home_state_shows_start_here_and_hides_results(library: Library) -> None:
    app = make_app(library)
    async with app.run_test(size=MEDIUM):
        screen = app.screen
        start = screen.query_one("#start")
        assert start.display is True
        assert start.border_title == "Start here"
        try_list = screen.query_one("#try", OptionList)
        assert try_list.option_count == len(TRY_QUERIES) == 4
        legend = str(screen.query_one("#legend", Static).content)
        assert legend.splitlines() == [
            "[homebrew]      installed by Homebrew",
            "[other]         installed another way",
            "[zsh builtin]   built into zsh",
            "[bash builtin]  built into bash",
            "(man)           manual page only",
        ]
        assert screen.query_one("#results").display is False
        assert screen.query_one("#nomatch").display is False
        assert screen.query_one("#recent").display is False
        assert screen.query_one("#query", Input).border_title == "Search"
        assert app.focused is screen.query_one("#query")


@pytest.mark.parametrize("how", ["enter", "click"])
async def test_selecting_a_try_query_runs_it(library: Library, how: str) -> None:
    app = make_app(library)
    async with app.run_test(size=MEDIUM) as pilot:
        screen = screen_of(app)
        index = TRY_QUERIES.index("list running processes")
        try_list = screen.query_one("#try", OptionList)
        if how == "enter":
            try_list.focus()
            try_list.highlighted = index
            await pilot.press("enter")
        else:
            await pilot.click("#try", offset=(2, index))
        await pilot.pause()

        assert screen.query_text == "list running processes"
        assert results_of(app).results[0].name == "ps"
        assert results_of(app).display is True
        assert app.focused is screen.query_one("#query")


async def test_no_match_shows_the_hint_and_the_nearest_names(library: Library) -> None:
    app = make_app(library)
    async with app.run_test(size=MEDIUM) as pilot:
        screen_of(app).set_query("zzzzqx")
        await pilot.pause()

        nomatch = app.screen.query_one("#nomatch", Static)
        text = str(nomatch.content)
        assert nomatch.display is True
        assert nomatch.border_title == "Results  0"
        assert text.splitlines()[0] == f'No match for "zzzzqx". {NO_MATCH_HINT}'
        nearest = library.nearest_names("zzzzqx")
        if nearest:
            assert text.splitlines()[1] == "Nearest: " + " · ".join(nearest)
        else:
            assert len(text.splitlines()) == 1
        assert results_of(app).display is False
        assert app.screen.query_one("#start").display is False
        assert app.messages_of(ResultList.Moved)[-1].result is None


async def test_no_match_lists_nearest_names_when_the_library_has_some(library: Library) -> None:
    query = "zzzzqx"
    assert library.search(query) == []
    assert library.nearest_names(query)
    app = make_app(library)
    async with app.run_test(size=MEDIUM) as pilot:
        screen_of(app).set_query(query)
        await pilot.pause()

        lines = str(app.screen.query_one("#nomatch", Static).content).splitlines()
        assert lines[1] == "Nearest: " + " · ".join(library.nearest_names(query))


async def test_clearing_the_query_returns_to_the_home_state(library: Library) -> None:
    app = make_app(library)
    async with app.run_test(size=MEDIUM) as pilot:
        screen_of(app).set_query("zzzzqx")
        await pilot.pause()
        screen_of(app).set_query("")
        await pilot.pause()

        assert app.screen.query_one("#nomatch").display is False
        assert app.screen.query_one("#start").display is True


# --- errors and construction ------------------------------------------------------------------


async def test_a_library_error_is_reported_and_never_crashes(library: Library) -> None:
    library.close()
    app = make_app(library)
    async with app.run_test(size=MEDIUM) as pilot:
        await type_text(pilot, "ls")
        await pilot.pause()

        status = screen_of(app).status
        assert status.tone == "error"
        assert status.message == "index unreadable: run leva --rebuild"
        assert results_of(app).display is False
        assert app.screen.query_one("#nomatch").display is False
        assert app.screen.query_one("#start").display is True


async def test_debounce_waits_for_the_timer_and_stops_the_previous_one(
    library: Library, monkeypatch: pytest.MonkeyPatch
) -> None:
    screen = SearchScreen(library, FakeClipboard(), debounce=0.03, status_duration=0)
    original = screen.set_timer
    recorded: list[tuple[float, Callable[[], None]]] = []
    stubs: list[StubTimer] = []

    def fake_set_timer(delay: float, callback: Callable[[], None], **kwargs: Any) -> Any:
        if delay != 0.03:
            return original(delay, callback, **kwargs)
        recorded.append((delay, callback))
        stubs.append(StubTimer())
        return stubs[-1]

    monkeypatch.setattr(screen, "set_timer", fake_set_timer)
    app = HostApp(lambda: screen)
    async with app.run_test(size=MEDIUM) as pilot:
        await type_text(pilot, "ls")
        await pilot.pause()

        assert [delay for delay, _ in recorded] == [0.03, 0.03]
        assert stubs[0].stopped is True
        assert stubs[1].stopped is False
        assert results_of(app).display is False

        recorded[-1][1]()
        await pilot.pause()

        assert results_of(app).display is True
        assert results_of(app).results[0].name == "ls"


async def test_initial_query_is_searched_on_mount_and_focused(library: Library) -> None:
    app = make_app(library, query="compress a folder")
    async with app.run_test(size=MEDIUM):
        assert results_of(app).results[0].name == "tar"
        assert results_of(app).display is True
        assert screen_of(app).query_text == "compress a folder"
        assert app.focused is app.screen.query_one("#query", Input)


def test_default_debounce_is_thirty_milliseconds() -> None:
    assert DEFAULT_DEBOUNCE == 0.03


@pytest.mark.parametrize("options", [{"debounce": -1}, {"limit": 0}])
def test_constructor_rejects_invalid_numbers(library: Library, options: dict[str, Any]) -> None:
    with pytest.raises(ValueError, match="must be"):
        SearchScreen(library, FakeClipboard(), **options)


class ListScreen(LevaScreen):
    def compose_body(self) -> ComposeResult:
        yield ResultList(id="list")


@pytest.mark.parametrize(
    ("names", "width"),
    [
        (["a", "abc"], 3),
        (["a", "x" * (NAME_COLUMN_MAX + 5)], NAME_COLUMN_MAX),
    ],
)
async def test_result_list_pads_names_to_the_widest_up_to_the_cap(
    names: list[str], width: int
) -> None:
    results = [make_result(name, entry_id=i) for i, name in enumerate(names, start=1)]
    app = HostApp(ListScreen)
    async with app.run_test(size=MEDIUM) as pilot:
        listing = app.screen.query_one("#list", ResultList)
        listing.show(results)
        await pilot.pause()

        first = listing.get_option_at_index(0).prompt
        assert isinstance(first, Text)
        assert first.plain == "a".ljust(width) + "  does a thing"
        assert listing.results == tuple(results)
        assert listing.highlighted == 0


async def test_result_list_show_replaces_the_options(library: Library) -> None:
    app = HostApp(ListScreen)
    async with app.run_test(size=MEDIUM) as pilot:
        listing = app.screen.query_one("#list", ResultList)
        listing.show([make_result("a"), make_result("b", entry_id=2)])
        listing.show([make_result("c", entry_id=3)])
        await pilot.pause()

        assert names_of(listing) == ["c"]
        assert listing.option_count == 1
        listing.show([])
        await pilot.pause()
        assert listing.results == ()
        assert listing.highlighted_result is None
        assert app.messages_of(ResultList.Moved)[-1].result is None


# --- layout and footer ------------------------------------------------------------------------


async def test_layout_switches_between_two_columns_and_one(library: Library) -> None:
    app = make_app(library)
    async with app.run_test(size=WIDE) as pilot:
        screen = app.screen
        left, right = screen.query_one("#left"), screen.query_one("#right")
        assert screen.has_class("-wide")
        assert right.region.x > left.region.x

        await pilot.resize_terminal(*MEDIUM)
        await pilot.pause()

        assert not screen.has_class("-wide")
        assert screen.query_one("#start").region.y >= left.region.bottom


async def test_right_column_is_hidden_when_nothing_in_it_shows(library: Library) -> None:
    app = make_app(library)
    async with app.run_test(size=MEDIUM) as pilot:
        assert app.screen.query_one("#right").display is True

        screen_of(app).set_query("ls")
        await pilot.pause()

        assert app.screen.query_one("#right").display is False


async def test_footer_shows_search_move_and_open(library: Library) -> None:
    app = make_app(library)
    async with app.run_test(size=MEDIUM) as pilot:
        await pilot.pause()

        keys = app.screen.query_one(FooterBar).render().plain
        assert "/ search" in keys

        screen_of(app).set_query("echo")
        await pilot.pause()

        keys = app.screen.query_one(FooterBar).render().plain
        assert "↑↓ move" in keys
        assert "Enter open" in keys

        results_of(app).focus()
        await pilot.pause()

        keys = app.screen.query_one(FooterBar).render().plain
        assert keys.count("Enter open") == 1
        assert not {"j ", "k ", "g ", "G "} & set(keys.split("   "))


async def test_footer_lists_no_move_or_open_key_when_there_is_no_list_to_use(
    library: Library,
) -> None:
    app = make_app(library)
    async with app.run_test(size=MEDIUM) as pilot:
        footer = app.screen.query_one(FooterBar)
        await pilot.pause()
        assert "↑↓" not in footer.render().plain, "the home has no Recent yet"
        assert "Enter" not in footer.render().plain

        screen_of(app).set_query("zzqqxxyy")
        await pilot.pause()
        assert "↑↓" not in footer.render().plain, "a search without a match has no list"
        assert "Enter" not in footer.render().plain


async def test_down_and_enter_from_the_box_use_the_recent_list_on_the_home(
    library: Library,
) -> None:
    app = make_app(library)
    async with app.run_test(size=MEDIUM) as pilot:
        screen = screen_of(app)
        await open_query(pilot, screen, "tar")
        await open_query(pilot, screen, "ps")
        screen.set_query("")
        await pilot.pause()
        assert "↑↓ move" in screen.query_one(FooterBar).render().plain
        assert "Enter open" in screen.query_one(FooterBar).render().plain

        await pilot.press("down", "enter")
        await pilot.pause()

        assert app.messages_of(OpenCard)[-1].card.entry.name == "tar"


async def test_enter_on_the_focused_results_opens_the_highlighted_row(library: Library) -> None:
    app = make_app(library)
    async with app.run_test(size=MEDIUM) as pilot:
        screen_of(app).set_query("echo")
        results_of(app).focus()
        await pilot.pause()

        await pilot.press("j", "enter")
        await pilot.pause()

        opened = app.messages_of(OpenCard)
        assert [message.card.entry.id for message in opened] == [
            results_of(app).results[1].entry_id
        ]


async def test_slash_moves_focus_to_the_input(library: Library) -> None:
    app = make_app(library)
    async with app.run_test(size=MEDIUM) as pilot:
        screen_of(app).set_query("ls")
        await pilot.pause()
        results_of(app).focus()
        await pilot.press("slash")

        assert app.focused is app.screen.query_one("#query")
        assert screen_of(app).query_text == "ls"


async def test_focus_query_focuses_the_input(library: Library) -> None:
    app = make_app(library)
    async with app.run_test(size=MEDIUM) as pilot:
        results_of(app).focus()
        screen_of(app).focus_query()
        await pilot.pause()

        assert app.focused is app.screen.query_one("#query")


# --- weak results ----------------------------------------------------------------------------


def weak_result(name: str) -> SearchResult:
    return replace(make_result(name), weak=True)


async def test_weak_results_wait_behind_a_last_row() -> None:
    app = HostApp(ListScreen)
    async with app.run_test(size=MEDIUM) as pilot:
        shown = app.screen.query_one("#list", ResultList)
        shown.show([make_result("tar"), weak_result("cd"), weak_result("du")])
        shown.focus()
        await pilot.pause()
        assert names_of(shown) == ["tar"]
        assert shown.option_count == 2
        assert str(shown.get_option_at_index(1).prompt) == more_label(2) == "2 more, less likely"

        await pilot.press("down")
        await pilot.pause()
        assert shown.highlighted_result is None

        await pilot.press("enter")
        await pilot.pause()
        assert names_of(shown) == ["tar", "cd", "du"]
        assert shown.option_count == 3
        assert shown.highlighted_result is not None
        assert shown.highlighted_result.name == "cd"
        assert app.messages_of(ResultList.Opened) == []


async def test_enter_in_the_input_on_the_more_row_shows_the_weak_results(
    library: Library, monkeypatch: pytest.MonkeyPatch
) -> None:
    found = [make_result("tar"), weak_result("cd")]
    monkeypatch.setattr(library, "search", lambda _query, _limit: found)
    app = make_app(library, query="tar")
    async with app.run_test(size=WIDE) as pilot:
        await pilot.pause()
        assert results_of(app).border_title == "Results  1"

        await pilot.press("down", "enter")
        await pilot.pause()

        assert names_of(results_of(app)) == ["tar", "cd"]
        assert results_of(app).border_title == "Results  2"
        assert app.messages_of(OpenCard) == []


async def test_recent_lists_an_opened_weak_result_by_name(
    library: Library, monkeypatch: pytest.MonkeyPatch
) -> None:
    strong = library.search("ps", 5)[0]
    weak = replace(library.search("tar", 5)[0], weak=True)
    monkeypatch.setattr(library, "search", lambda _query, _limit: [strong, weak])
    app = make_app(library, query="tar")
    async with app.run_test(size=WIDE) as pilot:
        await pilot.pause()
        await pilot.press("down", "enter")
        await pilot.pause()
        assert names_of(results_of(app)) == ["ps", "tar"]
        await pilot.press("enter")
        await pilot.pause()
        screen = screen_of(app)
        assert [result.name for result in screen.recent] == [weak.name]

        screen.set_query("")
        await pilot.pause()

        recent = screen.query_one("#recent", ResultList)
        assert names_of(recent) == [weak.name]
        assert recent.option_count == 1
