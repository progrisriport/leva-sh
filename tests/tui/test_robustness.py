"""Edge cases of TEST-STRATEGY §3 in the assembled app: resize, stray clicks, no `pbcopy`."""

from __future__ import annotations

from dataclasses import replace
from functools import partial
from pathlib import Path
from typing import Final

import pytest
from textual.widgets import Input

from leva.cli._wiring import open_library
from leva.clipboard import Clipboard, FakeClipboard, PbcopyClipboard
from leva.model import Subcommand
from leva.paths import LevaPaths
from leva.tui import LevaApp, StartTarget
from leva.tui.screens import CardScreen, SearchScreen
from leva.tui.widgets import CardView, ResultList, StatusLine, SubcommandList
from tests.support.index_factory import build_fixture_index
from tests.support.tui import MEDIUM, WIDE, type_text

NARROW: Final = (40, 10)
SIZES: Final = (WIDE, NARROW, MEDIUM, (60, 12), (300, 100), (1, 1), WIDE)


@pytest.fixture
def paths(tmp_path: Path) -> LevaPaths:
    paths = LevaPaths.resolve({"LEVA_HOME": str(tmp_path)}, tmp_path)
    build_fixture_index(paths.index_db)
    return paths


def make_app(paths: LevaPaths, start: StartTarget, clipboard: Clipboard) -> LevaApp:
    library = partial(open_library, paths.index_db)
    return LevaApp(library, clipboard, None, start, paths, needs_build=False)


async def test_resizing_keeps_the_query_and_the_selected_result(paths: LevaPaths) -> None:
    app = make_app(paths, StartTarget("search", ""), FakeClipboard())
    async with app.run_test(size=WIDE) as pilot:
        await type_text(pilot, "file")
        await pilot.press("down")
        await pilot.pause()
        before = app.screen.query_one(ResultList).highlighted_result
        assert before is not None

        for size in SIZES:
            await pilot.resize_terminal(*size)
            await pilot.pause()

        assert isinstance(app.screen, SearchScreen)
        assert app.screen.query_one(Input).value == "file"
        assert app.screen.query_one(ResultList).highlighted_result == before


async def test_resizing_keeps_the_open_card_and_its_tab(paths: LevaPaths) -> None:
    clipboard = FakeClipboard()
    app = make_app(paths, StartTarget("query", "tar"), clipboard)
    async with app.run_test(size=MEDIUM) as pilot:
        await pilot.press("2")
        await pilot.press("down")
        await pilot.pause()

        for size in SIZES:
            await pilot.resize_terminal(*size)
            await pilot.pause()
        await pilot.press("c")
        await pilot.pause()

        assert isinstance(app.screen, CardScreen)
        assert app.screen.query_one(CardView).border_title == "tar"
        assert clipboard.history == ("tar -xf archive.tar.gz",)


@pytest.mark.parametrize("query", ["", "tar"])
async def test_clicks_on_empty_areas_do_nothing(paths: LevaPaths, query: str) -> None:
    clipboard = FakeClipboard()
    app = make_app(paths, StartTarget("query" if query else "search", query), clipboard)
    async with app.run_test(size=WIDE) as pilot:
        await pilot.pause()
        screen = app.screen
        width, height = WIDE

        for offset in ((0, 0), (width - 1, 0), (width - 1, height // 2), (width - 1, height - 1)):
            await pilot.click(offset=offset)
            await pilot.pause()

        assert app.screen is screen
        assert clipboard.history == ()


async def test_a_mac_without_pbcopy_says_so_and_goes_on(paths: LevaPaths, tmp_path: Path) -> None:
    clipboard = PbcopyClipboard(binary=str(tmp_path / "no-pbcopy"))
    app = make_app(paths, StartTarget("query", "tar"), clipboard)
    async with app.run_test(size=MEDIUM) as pilot:
        await pilot.press("c")
        await pilot.pause()

        status = app.screen.query_one(StatusLine)
        assert (status.tone, status.message) == ("error", "clipboard unavailable")

        await pilot.press("2")
        await pilot.pause()
        assert app.screen.query_one("#examples-list").display is True


@pytest.mark.parametrize("size", [(80, 24), (60, 12)])
async def test_a_card_opens_at_its_first_line(paths: LevaPaths, size: tuple[int, int]) -> None:
    app = make_app(paths, StartTarget("query", "tar"), FakeClipboard())
    async with app.run_test(size=size) as pilot:
        await pilot.pause()
        overview = app.screen.query_one("#overview-body")
        assert overview.max_scroll_y > 0, "the card must not fit, or this proves nothing"
        assert overview.scroll_y == 0

        await pilot.press("2", "1")
        await pilot.pause()
        assert overview.scroll_y == 0


async def test_the_keyboard_reaches_every_line_of_the_overview(paths: LevaPaths) -> None:
    clipboard = FakeClipboard()
    app = make_app(paths, StartTarget("query", "tar"), clipboard)
    async with app.run_test(size=(80, 24)) as pilot:
        await pilot.pause()
        body = app.screen.query_one("#overview-body")
        examples = app.screen.query_one("#overview-examples")

        await pilot.press("pagedown")
        await pilot.pause()
        assert 0 < body.scroll_y <= body.size.height
        await pilot.press("end")
        await pilot.pause()
        assert body.scroll_y == body.max_scroll_y
        await pilot.press("home")
        await pilot.pause()
        assert body.scroll_y == 0

        await pilot.press("down")
        await pilot.pause()
        # the second example (lines 3 and 4) is on the screen, and it is what `c` copies
        second = examples.virtual_region.y + 2
        assert body.scroll_y <= second < second + 1 < body.scroll_y + body.size.height
        await pilot.press("c")
        assert clipboard.history == ("tar -xf archive.tar.gz",)


@pytest.mark.parametrize("size", [WIDE, (60, 24)])
async def test_a_result_row_is_cut_not_wrapped(paths: LevaPaths, size: tuple[int, int]) -> None:
    app = make_app(paths, StartTarget("search", ""), FakeClipboard())
    async with app.run_test(size=size) as pilot:
        await type_text(pilot, "file")
        await pilot.pause()
        rows = app.screen.query_one("#results", ResultList)
        rows.show([replace(result, summary="word " * 40) for result in rows.results])
        await pilot.pause()
        more = rows.option_count - len(rows.results)
        expected = more + sum(1 if result.via is None else 2 for result in rows.results)

        assert rows.virtual_size.height == expected
        painted = [rows.render_line(y).text for y in range(rows.size.height)]
        assert any(line.rstrip().endswith("…") for line in painted), "no summary was long enough"


async def test_a_subcommand_row_is_cut_not_wrapped(paths: LevaPaths) -> None:
    app = make_app(paths, StartTarget("query", "git"), FakeClipboard())
    async with app.run_test(size=(60, 24)) as pilot:
        await pilot.press("3")
        await pilot.pause()
        rows = app.screen.query_one(SubcommandList)
        long = Subcommand("bisect", "find the change that broke it " * 5, None, "curated")
        rows.show((long, long))
        await pilot.pause()

        assert rows.virtual_size.height == 2
        assert rows.render_line(0).text.rstrip().endswith("…")
