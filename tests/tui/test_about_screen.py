"""AboutScreen and the global `a` key: version, index facts, licences, attribution (D-070)."""

from __future__ import annotations

import threading
from collections.abc import Callable
from pathlib import Path

import pytest
from textual.pilot import Pilot
from textual.widgets import Input, Static

from leva.clipboard import FakeClipboard
from leva.ingest import BuildReport
from leva.library import IndexStats, Library
from leva.paths import LevaPaths
from leva.tui import LevaApp, StartTarget
from leva.tui.screens import AboutScreen, ErrorScreen, IngestScreen, NarrowScreen, SearchScreen
from leva.tui.screens.about import (
    CODE_LICENCE,
    CONTENT_LICENCE,
    NO_INDEX,
    UNKNOWN,
    about_text,
)
from leva.tui.widgets import FooterBar, ResultList
from tests.support.index_factory import load_fixture
from tests.support.tui import MEDIUM, FakeBuilder

VERSION = "9.9.9-test"
HOME_START = StartTarget("search", "")


def make_app(
    factory: Callable[[], Library],
    start: StartTarget = HOME_START,
    *,
    tmp_path: Path,
    needs_build: bool = False,
) -> LevaApp:
    return LevaApp(
        open_library=factory,
        clipboard=FakeClipboard(),
        builder=None,
        start=start,
        paths=LevaPaths(tmp_path, tmp_path / "config.toml", tmp_path / "logs"),
        needs_build=needs_build,
        debounce=0,
        status_duration=0,
        version=VERSION,
    )


def never_opened() -> Library:
    raise AssertionError("the library must not be opened when a build is needed")


def body_text(app: LevaApp) -> str:
    return str(app.screen.query_one("#about-body", Static).content)


async def open_about_from_results(app: LevaApp, pilot: Pilot[int]) -> None:
    """Move the focus off the search box (where `a` is text), then press `a`."""
    app.screen.query_one("#results", ResultList).focus()
    await pilot.press("a")
    await pilot.pause()


STATS = IndexStats(entries=12, man_pages=7, builtins=2, curated=3, examples=21, subcommands=9)
META = {
    "built_at": "2026-01-01T00:00:00+00:00",
    "macos_version": "26.2",
    "macos_build": "25C56",
    "leva_version": "1.2.3",
    "content_version": "c-7",
    "attribution": "Example shapes imitate tldr-pages entries.",
}


# --- about_text ----------------------------------------------------------------------------


def test_about_text_lists_every_group_with_index_facts() -> None:
    plain = about_text("1.0", META, STATS).plain

    for expected in (
        "leva",
        "1.0",
        "index",
        "2026-01-01T00:00:00+00:00",
        "26.2 (25C56)",
        "1.2.3",
        "c-7",
        "licences",
        CODE_LICENCE,
        CONTENT_LICENCE,
        "attribution",
        META["attribution"],
    ):
        assert expected in plain
    for label, count in (("entries", 12), ("curated", 3), ("examples", 21), ("subcommands", 9)):
        assert any(line.split() == [label, str(count)] for line in plain.splitlines()), (
            f"{label} {count}"
        )


def test_about_text_without_an_index_says_so_and_keeps_the_licences() -> None:
    plain = about_text("1.0", None, None).plain

    assert NO_INDEX in plain
    assert CODE_LICENCE in plain
    assert CONTENT_LICENCE in plain
    assert "attribution" not in plain
    assert "entries" not in plain


def test_about_text_shows_unknown_for_a_missing_meta_key() -> None:
    meta = {key: value for key, value in META.items() if key != "macos_version"}

    plain = about_text("1.0", meta, STATS).plain

    assert any(
        line.split()[:2] == ["macos", UNKNOWN] for line in plain.splitlines() if line.strip()
    )


def test_about_text_shows_unknown_for_every_missing_key() -> None:
    plain = about_text("1.0", {}, STATS).plain

    for label in ("built", "macos", "leva", "content"):
        assert any(
            line.split()[:2] == [label, UNKNOWN] for line in plain.splitlines() if line.strip()
        ), label


def test_about_text_omits_a_blank_attribution() -> None:
    meta = {**META, "attribution": "  \n "}

    assert "attribution" not in about_text("1.0", meta, STATS).plain


def test_about_text_without_stats_keeps_the_meta_rows() -> None:
    plain = about_text("1.0", META, None).plain

    assert "c-7" in plain
    assert not any(line.split()[:1] == ["entries"] for line in plain.splitlines() if line.strip())


# --- the screen ----------------------------------------------------------------------------


async def test_a_from_the_results_opens_about_with_the_facts(
    library: Library, tmp_path: Path
) -> None:
    app = make_app(lambda: library, StartTarget("search", "tar"), tmp_path=tmp_path)
    async with app.run_test(size=MEDIUM) as pilot:
        await pilot.pause()
        await open_about_from_results(app, pilot)
        assert isinstance(app.screen, AboutScreen)
        text = body_text(app)
        for expected in (
            VERSION,
            "0.0.0-fixture",
            "2026-01-01",
            CODE_LICENCE,
            CONTENT_LICENCE,
            load_fixture().meta["attribution"],
            UNKNOWN,
            str(library.stats().entries),
        ):
            assert expected in text
        assert app.screen.query_one("#about-body").border_title == "About"


@pytest.mark.parametrize("key", ["a", "escape"])
async def test_a_or_escape_closes_about(library: Library, tmp_path: Path, key: str) -> None:
    app = make_app(lambda: library, StartTarget("search", "tar"), tmp_path=tmp_path)
    async with app.run_test(size=MEDIUM) as pilot:
        await pilot.pause()
        home = app.screen
        await open_about_from_results(app, pilot)
        assert isinstance(app.screen, AboutScreen)
        await pilot.press(key)
        await pilot.pause()
        assert app.screen is home
        assert isinstance(app.screen, SearchScreen)


async def test_a_typed_in_the_search_box_is_text(library: Library, tmp_path: Path) -> None:
    app = make_app(lambda: library, tmp_path=tmp_path)
    async with app.run_test(size=MEDIUM) as pilot:
        await pilot.pause()
        assert isinstance(app.focused, Input)
        await pilot.press("a")
        await pilot.pause()
        assert isinstance(app.screen, SearchScreen)
        assert app.screen.query_text == "a"


async def test_about_from_the_error_screen_shows_no_index(tmp_path: Path) -> None:
    app = make_app(never_opened, tmp_path=tmp_path, needs_build=True)
    async with app.run_test(size=MEDIUM) as pilot:
        await pilot.pause()
        assert isinstance(app.screen, ErrorScreen)
        await pilot.press("a")
        await pilot.pause()
        assert isinstance(app.screen, AboutScreen)
        text = body_text(app)
        assert NO_INDEX in text
        assert VERSION in text
        assert "attribution" not in text
        assert app.screen.status.tone is None


async def test_about_with_a_closed_library_reports_the_error(
    library: Library, tmp_path: Path
) -> None:
    app = make_app(lambda: library, StartTarget("search", "tar"), tmp_path=tmp_path)
    async with app.run_test(size=MEDIUM) as pilot:
        await pilot.pause()
        library.close()
        await open_about_from_results(app, pilot)
        assert isinstance(app.screen, AboutScreen)
        assert app.screen.status.tone == "error"
        assert NO_INDEX in body_text(app)


async def test_a_does_nothing_on_the_narrow_screen(library: Library, tmp_path: Path) -> None:
    app = make_app(lambda: library, tmp_path=tmp_path)
    async with app.run_test(size=(50, 20)) as pilot:
        await pilot.pause()
        assert isinstance(app.screen, NarrowScreen)
        await pilot.press("a")
        await pilot.pause()
        assert isinstance(app.screen, NarrowScreen)


async def test_home_footer_shows_a_about_outside_the_search_box(
    library: Library, tmp_path: Path
) -> None:
    # In the search box `a` is text, so Textual leaves the app's letter keys out of the footer.
    app = make_app(lambda: library, StartTarget("search", "tar"), tmp_path=tmp_path)
    async with app.run_test(size=MEDIUM) as pilot:
        await pilot.pause()
        app.screen.query_one("#results", ResultList).focus()
        await pilot.pause()
        assert "a about" in app.screen.query_one(FooterBar).render().plain


async def test_about_footer_shows_the_close_key(library: Library, tmp_path: Path) -> None:
    app = make_app(lambda: library, StartTarget("search", "tar"), tmp_path=tmp_path)
    async with app.run_test(size=MEDIUM) as pilot:
        await pilot.pause()
        await open_about_from_results(app, pilot)
        assert "Esc close" in app.screen.query_one(FooterBar).render().plain


async def test_a_is_disabled_while_a_build_runs(tmp_path: Path) -> None:
    report = BuildReport(
        entries=1, man_pages=1, skipped=(), curated=0, seconds=0.0, digest="sha256:test"
    )
    builder = FakeBuilder([report], gate=threading.Event())
    app = LevaApp(
        open_library=never_opened,
        clipboard=FakeClipboard(),
        builder=builder,
        start=HOME_START,
        paths=LevaPaths(tmp_path, tmp_path / "config.toml", tmp_path / "logs"),
        needs_build=True,
        debounce=0,
        status_duration=0,
        progress_interval=0,
        version=VERSION,
    )
    async with app.run_test(size=MEDIUM) as pilot:
        await pilot.pause()
        screen = app.screen
        assert isinstance(screen, IngestScreen)
        await pilot.press("a")
        await pilot.pause()
        assert app.screen is screen
