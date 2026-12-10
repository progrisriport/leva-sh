"""SVG snapshots of every screen at 120x40 and 70x30 over the fixture index (D-070).

Update only with `--snapshot-update` and look at every changed SVG. Each shot is made
deterministic: a fixed clock and version, the fixture `built_at`, no debounce, no status timer and
no cursor blink.
"""

from __future__ import annotations

import threading
from collections.abc import Awaitable, Callable
from pathlib import Path
from typing import Any, Final

import pytest
from textual.pilot import Pilot
from textual.screen import Screen
from textual.widgets import Input

from leva.clipboard import FakeClipboard
from leva.ingest import BuildReport, ProgressSink
from leva.library import Library
from leva.paths import LevaPaths
from leva.repo import Repository
from leva.search import Searcher
from leva.store import open_readonly
from leva.tui import LevaApp, StartTarget
from leva.tui.screens import IngestScreen
from tests.support.tui import FakeBuilder

SIZES: Final = [(120, 40), (70, 30)]
SIZE_IDS: Final = ["120x40", "70x30"]
TABS: Final = [
    ("1", "overview"),
    ("2", "examples"),
    ("3", "subcommands"),
    ("4", "related"),
    ("5", "manual"),
]
VERSION: Final = "9.9.9-test"
REPORT: Final = BuildReport(
    entries=3, man_pages=2, skipped=(), curated=1, seconds=0.1, digest="sha256:snapshot"
)
POLLS: Final = 200

RunBefore = Callable[[Pilot[Any]], Awaitable[None]]


def fixed_clock() -> float:
    return 100.0


def make_app(
    fixture_index: Path,
    tmp_path: Path,
    start: StartTarget,
    *,
    needs_build: bool = False,
    builder: FakeBuilder | None = None,
) -> LevaApp:
    def open_library() -> Library:
        repo = Repository(open_readonly(fixture_index))
        return Library(repo, Searcher(repo))

    return LevaApp(
        open_library=open_library,
        clipboard=FakeClipboard(),
        builder=builder,
        start=start,
        paths=LevaPaths(tmp_path, tmp_path / "config.toml", tmp_path / "logs"),
        needs_build=needs_build,
        debounce=0,
        status_duration=0,
        clock=fixed_clock,
        progress_interval=0,
        version=VERSION,
    )


async def settle(pilot: Pilot[Any], *keys: str) -> None:
    """Press `keys`, stop the cursor blink of every input and let the screen redraw."""
    if keys:
        await pilot.press(*keys)
    await pilot.pause()
    for box in pilot.app.screen.query(Input):
        box.cursor_blink = False
    await pilot.pause()


def pressing(*keys: str) -> RunBefore:
    async def run_before(pilot: Pilot[Any]) -> None:
        await settle(pilot, *keys)

    return run_before


async def about_after_results_focus(pilot: Pilot[Any]) -> None:
    """Move the focus off the search box (where `a` is text), then open About."""
    await pilot.pause()
    pilot.app.screen.query_one("#results").focus()
    await settle(pilot, "a")


def report_progress(sink: ProgressSink) -> None:
    """The build the snapshot freezes: scan done, render at 17 of 40, one warning."""
    sink.phase("scan", None)
    sink.phase("render", 40)
    sink.advance(17)
    sink.warn("skipped")


def reported_17(screen: Screen[Any]) -> bool:
    return isinstance(screen, IngestScreen) and any(
        phase.done == 17 for phase in screen.progress.phases
    )


async def ingest_progress(pilot: Pilot[Any]) -> None:
    """Wait (bounded, no sleeps) until the held build has reported 17 units, then settle."""
    for _ in range(POLLS):
        await pilot.pause()
        if reported_17(pilot.app.screen):
            await settle(pilot)
            return
    raise AssertionError("the build never reported its progress")


@pytest.mark.parametrize("size", SIZES, ids=SIZE_IDS)
def test_search_results(
    snap_compare: Any, fixture_index: Path, tmp_path: Path, size: tuple[int, int]
) -> None:
    app = make_app(fixture_index, tmp_path, StartTarget("search", "tar"))
    assert snap_compare(app, terminal_size=size, run_before=pressing())


@pytest.mark.parametrize("size", SIZES, ids=SIZE_IDS)
def test_search_home(
    snap_compare: Any, fixture_index: Path, tmp_path: Path, size: tuple[int, int]
) -> None:
    app = make_app(fixture_index, tmp_path, StartTarget("search", ""))
    assert snap_compare(app, terminal_size=size, run_before=pressing())


@pytest.mark.parametrize("size", SIZES, ids=SIZE_IDS)
@pytest.mark.parametrize(("key", "tab"), TABS, ids=[tab for _, tab in TABS])
def test_card_tab(
    snap_compare: Any,
    fixture_index: Path,
    tmp_path: Path,
    size: tuple[int, int],
    key: str,
    tab: str,
) -> None:
    app = make_app(fixture_index, tmp_path, StartTarget("card", "git"))
    assert snap_compare(app, terminal_size=size, run_before=pressing(key))


@pytest.mark.parametrize("size", SIZES, ids=SIZE_IDS)
def test_ingest_progress(
    snap_compare: Any, fixture_index: Path, tmp_path: Path, size: tuple[int, int]
) -> None:
    # The gate is never released: leaving the app cancels the build (`IngestScreen.on_unmount`).
    builder = FakeBuilder([REPORT], script=report_progress, gate=threading.Event())
    app = make_app(
        fixture_index, tmp_path, StartTarget("search", ""), needs_build=True, builder=builder
    )
    assert snap_compare(app, terminal_size=size, run_before=ingest_progress)


@pytest.mark.parametrize("size", SIZES, ids=SIZE_IDS)
def test_about(
    snap_compare: Any, fixture_index: Path, tmp_path: Path, size: tuple[int, int]
) -> None:
    app = make_app(fixture_index, tmp_path, StartTarget("search", "tar"))
    assert snap_compare(app, terminal_size=size, run_before=about_after_results_focus)


@pytest.mark.parametrize("size", SIZES, ids=SIZE_IDS)
def test_help(
    snap_compare: Any, fixture_index: Path, tmp_path: Path, size: tuple[int, int]
) -> None:
    app = make_app(fixture_index, tmp_path, StartTarget("card", "git"))
    assert snap_compare(app, terminal_size=size, run_before=pressing("question_mark"))


@pytest.mark.parametrize("size", SIZES, ids=SIZE_IDS)
def test_error_index_missing(
    snap_compare: Any, fixture_index: Path, tmp_path: Path, size: tuple[int, int]
) -> None:
    app = make_app(fixture_index, tmp_path, StartTarget("search", ""), needs_build=True)
    assert snap_compare(app, terminal_size=size, run_before=pressing())


@pytest.mark.parametrize("size", [(50, 20), (80, 10)], ids=["narrow-50x20", "short-80x10"])
def test_size_guard(
    snap_compare: Any, fixture_index: Path, tmp_path: Path, size: tuple[int, int]
) -> None:
    app = make_app(fixture_index, tmp_path, StartTarget("search", ""))
    assert snap_compare(app, terminal_size=size, run_before=pressing())
