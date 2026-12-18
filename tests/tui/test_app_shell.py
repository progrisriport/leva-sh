"""LevaApp: start routing, global keys, help, narrow screen, error screens, rebuild double press."""

from __future__ import annotations

from collections.abc import Callable
from pathlib import Path

import pytest
from textual.binding import Binding
from textual.pilot import Pilot
from textual.widgets import Input, Static

from leva.clipboard import FakeClipboard
from leva.library import Library
from leva.model import IndexUnavailableError
from leva.paths import LevaPaths
from leva.placeholders import to_plain
from leva.repo import Repository
from leva.search import Searcher
from leva.store import open_readonly
from leva.tui import LevaApp, StartTarget
from leva.tui._confirm import REBUILD_WINDOW, DoublePress
from leva.tui.screens import (
    CardScreen,
    ErrorScreen,
    HelpScreen,
    NarrowScreen,
    SearchScreen,
)
from leva.tui.screens.help import KEY_GROUPS, filter_groups
from leva.tui.screens.narrow import NARROW_TEXT, SHORT_TEXT, size_message, too_small
from leva.tui.widgets import FooterBar, HeaderBox, ResultList
from tests.support.tui import MEDIUM, type_text

HOME_START = StartTarget("search", "")


class FakeClock:
    """List-backed clock: `now` moves only when a test advances it."""

    def __init__(self) -> None:
        self.now = 100.0

    def __call__(self) -> float:
        return self.now


def make_app(
    factory: Callable[[], Library],
    start: StartTarget = HOME_START,
    *,
    tmp_path: Path,
    needs_build: bool = False,
    clock: Callable[[], float] | None = None,
    clipboard: FakeClipboard | None = None,
) -> LevaApp:
    return LevaApp(
        open_library=factory,
        clipboard=clipboard or FakeClipboard(),
        builder=None,
        start=start,
        paths=LevaPaths(tmp_path, tmp_path / "config.toml", tmp_path / "logs"),
        needs_build=needs_build,
        debounce=0,
        status_duration=0,
        clock=clock or FakeClock(),
    )


async def test_start_search_blank_shows_home_state(library: Library, tmp_path: Path) -> None:
    app = make_app(lambda: library, tmp_path=tmp_path)
    async with app.run_test(size=MEDIUM) as pilot:
        await pilot.pause()
        assert isinstance(app.screen, SearchScreen)
        assert app.screen.query_text == ""
        assert not app.screen.query_one("#results").display
        assert app.library is library
        assert app.theme == "leva"


async def test_start_search_with_text_shows_results(library: Library, tmp_path: Path) -> None:
    app = make_app(lambda: library, StartTarget("search", "compress a folder"), tmp_path=tmp_path)
    async with app.run_test(size=MEDIUM) as pilot:
        await pilot.pause()
        assert isinstance(app.screen, SearchScreen)
        assert app.screen.query_text == "compress a folder"
        first = app.screen.query_one("#results", ResultList).highlighted_result
        assert first is not None
        assert first.name == "tar"


async def test_start_query_exact_name_opens_the_card_on_top_of_home(
    library: Library, tmp_path: Path
) -> None:
    app = make_app(lambda: library, StartTarget("query", "tar"), tmp_path=tmp_path)
    async with app.run_test(size=MEDIUM) as pilot:
        await pilot.pause()
        assert isinstance(app.screen, CardScreen)
        assert app.screen.card.entry.name == "tar"
        await pilot.press("escape")
        await pilot.pause()
        assert isinstance(app.screen, SearchScreen)
        assert app.screen.query_text == ""


async def test_start_git_commit_card_breadcrumb_is_git_commit(
    library: Library, tmp_path: Path
) -> None:
    app = make_app(lambda: library, StartTarget("query", "git commit"), tmp_path=tmp_path)
    async with app.run_test(size=MEDIUM) as pilot:
        await pilot.pause()
        assert isinstance(app.screen, CardScreen)
        assert app.screen.card.entry.name == "git-commit"
        assert app.screen.card.breadcrumb == ("git", "commit")


async def test_start_card_alias_opens_the_aliased_entry(library: Library, tmp_path: Path) -> None:
    app = make_app(lambda: library, StartTarget("card", "zcat"), tmp_path=tmp_path)
    async with app.run_test(size=MEDIUM) as pilot:
        await pilot.pause()
        assert isinstance(app.screen, CardScreen)
        assert app.screen.card.entry.name == "gzip"


async def test_start_query_without_exact_match_prefills_the_search(
    library: Library, tmp_path: Path
) -> None:
    app = make_app(lambda: library, StartTarget("query", "compress a folder"), tmp_path=tmp_path)
    async with app.run_test(size=MEDIUM) as pilot:
        await pilot.pause()
        assert isinstance(app.screen, SearchScreen)
        assert app.screen.query_text == "compress a folder"
        assert app.screen.query_one("#results", ResultList).highlighted_result is not None


async def test_enter_opens_the_card_and_c_copies_the_first_example(
    library: Library, tmp_path: Path
) -> None:
    clipboard = FakeClipboard()
    app = make_app(lambda: library, tmp_path=tmp_path, clipboard=clipboard)
    async with app.run_test(size=MEDIUM) as pilot:
        await type_text(pilot, "tar")
        await pilot.press("enter")
        await pilot.pause()
        assert isinstance(app.screen, CardScreen)
        assert app.screen.card.entry.name == "tar"
        await pilot.press("c")
        await pilot.pause()
        assert clipboard.last == to_plain(app.screen.card.examples[0].cmd)


async def test_slash_from_the_card_returns_home_with_the_input_focused(
    library: Library, tmp_path: Path
) -> None:
    app = make_app(lambda: library, StartTarget("query", "tar"), tmp_path=tmp_path)
    async with app.run_test(size=MEDIUM) as pilot:
        await pilot.pause()
        assert isinstance(app.screen, CardScreen)
        await pilot.press("slash")
        await pilot.pause()
        assert isinstance(app.screen, SearchScreen)
        assert isinstance(app.screen.focused, Input)
        assert app.screen.focused.id == "query"


async def test_q_types_in_the_input_and_quits_from_the_list(
    library: Library, tmp_path: Path
) -> None:
    app = make_app(lambda: library, StartTarget("search", "tar"), tmp_path=tmp_path)
    async with app.run_test(size=MEDIUM) as pilot:
        await pilot.pause()
        assert isinstance(app.screen, SearchScreen)
        app.screen.set_query("")
        await pilot.press("q")
        await pilot.pause()
        assert app.screen.query_text == "q"
        assert app.return_value is None
        app.screen.set_query("tar")
        app.screen.query_one("#results", ResultList).focus()
        await pilot.press("q")
    assert app.return_value == 0


async def test_ctrl_c_quits_even_with_the_input_focused(library: Library, tmp_path: Path) -> None:
    app = make_app(lambda: library, tmp_path=tmp_path)
    async with app.run_test(size=MEDIUM) as pilot:
        await pilot.pause()
        assert isinstance(app.screen.focused, Input)
        await pilot.press("ctrl+c")
    assert app.return_value == 0


async def test_global_keys_typed_in_the_input_are_text(library: Library, tmp_path: Path) -> None:
    clock = FakeClock()
    app = make_app(lambda: library, tmp_path=tmp_path, clock=clock)
    async with app.run_test(size=MEDIUM) as pilot:
        await pilot.pause()
        screen = app.screen
        assert isinstance(screen, SearchScreen)
        await pilot.press("r", "r", "question_mark", "slash")
        await pilot.pause()
        assert app.screen is screen
        assert screen.query_text == "rr?/"
        assert screen.status.message == ""


async def _open_help(app: LevaApp, pilot: Pilot[int]) -> HelpScreen:
    """Move the focus to the results and press `?`; return the help screen on top."""
    screen = app.screen
    assert isinstance(screen, SearchScreen)
    screen.query_one("#results", ResultList).focus()
    await pilot.press("question_mark")
    await pilot.pause()
    assert isinstance(app.screen, HelpScreen)
    return app.screen


async def test_help_lists_groups_filters_and_closes(library: Library, tmp_path: Path) -> None:
    app = make_app(lambda: library, StartTarget("search", "tar"), tmp_path=tmp_path)
    async with app.run_test(size=MEDIUM) as pilot:
        await pilot.pause()
        help_screen = await _open_help(app, pilot)
        body = _help_text(help_screen)
        for group, _rows in KEY_GROUPS:
            assert group in body
        await type_text(pilot, "copy")
        filtered = _help_text(help_screen)
        assert "copy" in filtered
        assert "focus search" not in filtered
        help_screen.query_one("#help-filter", Input).value = ""
        await type_text(pilot, "zzz")
        assert "no matching keys" in _help_text(help_screen)
        await pilot.press("escape")
        await pilot.pause()
        assert isinstance(app.screen, SearchScreen)


async def test_question_mark_toggles_the_help_screen(library: Library, tmp_path: Path) -> None:
    app = make_app(lambda: library, StartTarget("search", "tar"), tmp_path=tmp_path)
    async with app.run_test(size=MEDIUM) as pilot:
        await pilot.pause()
        help_screen = await _open_help(app, pilot)
        help_screen.set_focus(None)
        await pilot.press("question_mark")
        await pilot.pause()
        assert isinstance(app.screen, SearchScreen)


async def test_question_mark_in_the_help_filter_is_text_and_the_help_does_not_say_it_hides(
    library: Library, tmp_path: Path
) -> None:
    # The filter box always has the focus, so `?` types there (D-066): only Esc can close the help.
    app = make_app(lambda: library, StartTarget("search", "tar"), tmp_path=tmp_path)
    async with app.run_test(size=MEDIUM) as pilot:
        await pilot.pause()
        await _open_help(app, pilot)

        await pilot.press("question_mark")
        await pilot.pause()

        assert isinstance(app.screen, HelpScreen)
        assert app.screen.query_one("#help-filter", Input).value == "?"
        global_keys = dict(KEY_GROUPS[0][1])
        assert global_keys["?"] == "show this help"
        assert global_keys["Esc"] == "back, close"


async def test_the_help_scrolls_to_its_last_key_while_the_filter_has_the_focus(
    library: Library, tmp_path: Path
) -> None:
    app = make_app(lambda: library, StartTarget("search", "tar"), tmp_path=tmp_path)
    async with app.run_test(size=(60, 12)) as pilot:
        await pilot.pause()
        help_screen = await _open_help(app, pilot)
        body = help_screen.query_one("#body")
        scroll = help_screen.query_one("#keys-scroll")
        assert body.region.contains_region(scroll.region)
        assert scroll.max_scroll_y > 0
        assert "↑↓" in _footer_keys(app)
        await pilot.press("down")
        assert scroll.scroll_y == 1
        await pilot.press("up")
        assert scroll.scroll_y == 0
        for _ in range(scroll.max_scroll_y):
            await pilot.press("pagedown")
        await pilot.pause()
        assert scroll.scroll_y == scroll.max_scroll_y
        assert app.focused is help_screen.query_one("#help-filter")
        await pilot.press("pageup")
        assert scroll.scroll_y < scroll.max_scroll_y


def _help_text(screen: HelpScreen) -> str:
    return "\n".join(str(widget.render()) for widget in screen.query("#keys-body").results(Static))


def test_filter_groups_blank_keeps_everything() -> None:
    assert filter_groups(KEY_GROUPS, "") == KEY_GROUPS
    assert filter_groups(KEY_GROUPS, "   ") == KEY_GROUPS


def test_filter_groups_matches_key_or_description_case_insensitively() -> None:
    by_desc = filter_groups(KEY_GROUPS, "COPY")
    assert by_desc
    assert all("copy" in (key + desc).casefold() for _, rows in by_desc for key, desc in rows)
    by_key = filter_groups(KEY_GROUPS, " ctrl+c ")
    assert [key for _, rows in by_key for key, _ in rows] == ["ctrl+c"]


def test_filter_groups_drops_empty_groups() -> None:
    kept = filter_groups(KEY_GROUPS, "copy")
    assert [name for name, _ in kept] == ["card"]
    assert filter_groups(KEY_GROUPS, "zzz") == ()


async def test_every_shown_binding_is_documented_in_the_help(
    library: Library, tmp_path: Path
) -> None:
    documented = " ".join(key for _, rows in KEY_GROUPS for key, _ in rows)
    app = make_app(lambda: library, StartTarget("search", "tar"), tmp_path=tmp_path)
    async with app.run_test(size=MEDIUM) as pilot:
        await pilot.pause()
        for binding in LevaApp.BINDINGS:
            assert isinstance(binding, Binding)
            if binding.show:
                assert (binding.key_display or binding.key) in documented
        shown = _footer_keys(app)
        assert shown
        await pilot.press("enter")
        await pilot.pause()
        assert isinstance(app.screen, CardScreen)
        shown += _footer_keys(app)
    for key in shown:
        assert key in documented, key


def _footer_keys(app: LevaApp) -> list[str]:
    return [
        app.get_key_display(active.binding)
        for active in app.screen.active_bindings.values()
        if active.binding.show
    ]


async def test_narrow_screen_replaces_the_screen_and_gives_it_back(
    library: Library, tmp_path: Path
) -> None:
    app = make_app(lambda: library, tmp_path=tmp_path)
    async with app.run_test(size=(50, 20)) as pilot:
        await pilot.pause()
        assert isinstance(app.screen, NarrowScreen)
        assert app.screen.message == NARROW_TEXT
        assert len(app.screen.query(HeaderBox)) == 1
        assert len(app.screen.query(FooterBar)) == 1
        await pilot.resize_terminal(80, 30)
        await pilot.pause()
        assert isinstance(app.screen, SearchScreen)
        await pilot.resize_terminal(80, 10)
        await pilot.pause()
        assert isinstance(app.screen, NarrowScreen)
        assert app.screen.message == SHORT_TEXT
        await pilot.resize_terminal(40, 10)
        await pilot.pause()
        assert isinstance(app.screen, NarrowScreen)
        assert app.screen.message == NARROW_TEXT


async def test_narrow_screen_returns_to_the_card_that_was_open(
    library: Library, tmp_path: Path
) -> None:
    app = make_app(lambda: library, StartTarget("query", "tar"), tmp_path=tmp_path)
    async with app.run_test(size=MEDIUM) as pilot:
        await pilot.pause()
        card_screen = app.screen
        assert isinstance(card_screen, CardScreen)
        await pilot.resize_terminal(50, 20)
        await pilot.pause()
        assert isinstance(app.screen, NarrowScreen)
        await pilot.resize_terminal(80, 30)
        await pilot.pause()
        assert app.screen is card_screen


async def test_keys_do_nothing_on_the_narrow_screen(library: Library, tmp_path: Path) -> None:
    app = make_app(lambda: library, tmp_path=tmp_path)
    async with app.run_test(size=(50, 20)) as pilot:
        await pilot.pause()
        await pilot.press("question_mark", "slash", "a", "r", "r")
        await pilot.pause()
        assert isinstance(app.screen, NarrowScreen)
        assert app.screen.status.message == ""
        assert _footer_keys(app) == ["q"]
        box = app.screen.query_one("#size-message", Static)
        assert box.has_class("box")
        assert box.border_title == "Terminal"


@pytest.mark.parametrize(
    ("width", "height", "small"),
    [(59, 30, True), (60, 30, False), (80, 11, True), (80, 12, False), (59, 11, True)],
)
def test_too_small_boundaries(width: int, height: int, small: bool) -> None:
    assert too_small(width, height) is small


def test_size_message_prefers_the_width() -> None:
    assert size_message(59, 30) == NARROW_TEXT
    assert size_message(59, 11) == NARROW_TEXT
    assert size_message(60, 11) == SHORT_TEXT


async def test_rebuild_needs_a_second_press_within_the_window(
    library: Library, tmp_path: Path
) -> None:
    clock = FakeClock()
    app = make_app(lambda: library, StartTarget("search", "tar"), tmp_path=tmp_path, clock=clock)
    async with app.run_test(size=MEDIUM) as pilot:
        await pilot.pause()
        screen = app.screen
        assert isinstance(screen, SearchScreen)
        screen.query_one("#results", ResultList).focus()
        await pilot.press("r")
        assert screen.status.message == "press r again to rebuild"
        assert screen.status.tone == "hint"
        clock.now += 1.0
        await pilot.press("r")
        assert screen.status.message == "rebuild unavailable: run leva --rebuild"
        assert screen.status.tone == "error"


async def test_rebuild_presses_far_apart_only_hint(library: Library, tmp_path: Path) -> None:
    clock = FakeClock()
    app = make_app(lambda: library, StartTarget("search", "tar"), tmp_path=tmp_path, clock=clock)
    async with app.run_test(size=MEDIUM) as pilot:
        await pilot.pause()
        screen = app.screen
        assert isinstance(screen, SearchScreen)
        screen.query_one("#results", ResultList).focus()
        await pilot.press("r")
        clock.now += 4.0
        await pilot.press("r")
        assert screen.status.message == "press r again to rebuild"
        assert screen.status.tone == "hint"


def test_double_press_rejects_a_non_positive_window() -> None:
    with pytest.raises(ValueError, match="window"):
        DoublePress(0)
    with pytest.raises(ValueError, match="window"):
        DoublePress(-1.0)


def test_double_press_confirms_a_pair_then_starts_over() -> None:
    clock = FakeClock()
    press = DoublePress(clock=clock)
    assert press.press() is False
    clock.now += REBUILD_WINDOW
    assert press.press() is True
    assert press.press() is False


def test_double_press_outside_the_window_does_not_confirm() -> None:
    clock = FakeClock()
    press = DoublePress(2.0, clock)
    assert press.press() is False
    clock.now += 2.5
    assert press.press() is False
    clock.now += 0.5
    assert press.press() is True


async def test_needs_build_shows_the_error_screen_and_skips_the_library(
    tmp_path: Path,
) -> None:
    calls: list[int] = []

    def factory() -> Library:
        calls.append(1)
        raise AssertionError("open_library must not be called")

    app = make_app(factory, tmp_path=tmp_path, needs_build=True)
    async with app.run_test(size=MEDIUM) as pilot:
        await pilot.pause()
        assert isinstance(app.screen, ErrorScreen)
        text = _static_text(app.screen)
        assert "index missing" in text
        assert "run leva --rebuild" in text
        assert app.library is None
        assert _footer_keys(app) == ["?", "a", "q"]  # no home, so `/` has nowhere to go
        await pilot.press("q")
    assert calls == []
    assert app.return_value == 0


async def test_open_library_failure_shows_the_error_screen(tmp_path: Path) -> None:
    def factory() -> Library:
        raise IndexUnavailableError("index unreadable", hint="run leva --rebuild")

    app = make_app(factory, tmp_path=tmp_path)
    async with app.run_test(size=MEDIUM) as pilot:
        await pilot.pause()
        assert isinstance(app.screen, ErrorScreen)
        text = _static_text(app.screen)
        assert "index unreadable" in text
        assert "run leva --rebuild" in text
        assert app.library is None


def _static_text(screen: ErrorScreen) -> str:
    return "\n".join(str(widget.render()) for widget in screen.query("#body Static"))


async def test_library_error_after_start_is_a_red_line_not_a_crash(
    library: Library, tmp_path: Path
) -> None:
    app = make_app(lambda: library, tmp_path=tmp_path)
    async with app.run_test(size=MEDIUM) as pilot:
        await pilot.pause()
        assert app.library is not None
        app.library.close()
        await type_text(pilot, "ls")
        await pilot.pause()
        assert isinstance(app.screen, SearchScreen)
        assert app.screen.status.tone == "error"


async def test_error_in_start_card_lookup_goes_to_the_home_status(
    fixture_index: Path, tmp_path: Path
) -> None:
    repo = Repository(open_readonly(fixture_index))
    lib = Library(repo, Searcher(repo))
    lib.close()
    app = make_app(lambda: lib, StartTarget("query", "tar"), tmp_path=tmp_path)
    async with app.run_test(size=MEDIUM) as pilot:
        await pilot.pause()
        assert isinstance(app.screen, SearchScreen)
        assert app.screen.status.tone == "error"


async def test_every_screen_has_one_header_and_one_footer(library: Library, tmp_path: Path) -> None:
    app = make_app(lambda: library, StartTarget("search", "tar"), tmp_path=tmp_path)
    async with app.run_test(size=MEDIUM) as pilot:
        await pilot.pause()
        _assert_chrome(app)
        await _open_help(app, pilot)
        _assert_chrome(app)
        await pilot.press("escape")
        await pilot.press("enter")
        await pilot.pause()
        assert isinstance(app.screen, CardScreen)
        _assert_chrome(app)
        await pilot.resize_terminal(50, 20)
        await pilot.pause()
        assert isinstance(app.screen, NarrowScreen)
        _assert_chrome(app)
    failing = make_app(lambda: library, tmp_path=tmp_path, needs_build=True)
    async with failing.run_test(size=MEDIUM) as pilot:
        await pilot.pause()
        assert isinstance(failing.screen, ErrorScreen)
        _assert_chrome(failing)


def _assert_chrome(app: LevaApp) -> None:
    assert len(app.screen.query(HeaderBox)) == 1
    assert len(app.screen.query(FooterBar)) == 1


async def test_exit_closes_the_library(fixture_index: Path, tmp_path: Path) -> None:
    repo = Repository(open_readonly(fixture_index))
    lib = Library(repo, Searcher(repo))
    app = make_app(lambda: lib, tmp_path=tmp_path)
    async with app.run_test(size=MEDIUM) as pilot:
        await pilot.pause()
        await pilot.press("ctrl+c")
    with pytest.raises(IndexUnavailableError):
        lib.search("zz")


def test_tui_package_exports_the_app() -> None:
    from leva import tui

    assert tui.LevaApp is LevaApp
    assert tui.StartTarget is StartTarget
    assert StartTarget("query", "x") == ("query", "x")
