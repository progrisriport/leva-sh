"""IngestScreen: throttled progress, progress lines, the in-app build and rebuild flow (D-068)."""

from __future__ import annotations

import threading
from collections.abc import Callable
from pathlib import Path

import pytest
from textual.pilot import Pilot
from textual.widgets import Static

from leva.clipboard import FakeClipboard
from leva.ingest import BuildReport, ProgressSink
from leva.library import Library
from leva.model import ContentError, IndexUnavailableError, IngestError
from leva.paths import LevaPaths
from leva.repo import Repository
from leva.search import Searcher
from leva.store import open_readonly
from leva.tui import LevaApp, StartTarget
from leva.tui.app import SYSTEM_CHANGED_HINT, built_message
from leva.tui.screens import CardScreen, IngestScreen, NarrowScreen, SearchScreen
from leva.tui.screens.ingest import (
    BAR_WIDTH,
    FIRST_RUN_TAGLINE,
    PHASE_LABELS,
    PROGRESS_INTERVAL,
    REBUILD_TAGLINE,
    PhaseProgress,
    ProgressState,
    ThrottledProgress,
    render_progress,
)
from leva.tui.theme import STYLE_ACCENT, STYLE_SECONDARY
from leva.tui.widgets import FooterBar, HeaderBox
from tests.support.index_factory import build_fixture_index
from tests.support.tui import MEDIUM, FakeBuilder

HOME_START = StartTarget("search", "")
REPORT = BuildReport(entries=3, man_pages=2, skipped=(), curated=1, seconds=0.1, digest="d")


class FakeClock:
    """Clock that moves only when a test advances it."""

    def __init__(self) -> None:
        self.now = 100.0

    def __call__(self) -> float:
        return self.now


def test_throttled_progress_publishes_a_phase_start_at_once() -> None:
    published: list[ProgressState] = []
    sink = ThrottledProgress(published.append, clock=FakeClock())
    sink.phase("scan", None)
    assert published == [ProgressState((PhaseProgress("scan", None, 0),), 0)]
    assert sink.state == published[0]


def test_throttled_progress_publishes_advances_at_most_once_per_interval() -> None:
    clock = FakeClock()
    published: list[ProgressState] = []
    sink = ThrottledProgress(published.append, interval=0.5, clock=clock)
    sink.phase("render", 10)
    for expected in (1, 2, 3):
        sink.advance()
        assert len(published) == 1
        assert sink.state.phases[-1].done == expected
    clock.now += 0.5
    sink.advance()
    assert len(published) == 2
    assert published[-1].phases[-1].done == 4
    assert sink.state.phases[-1].done == 4


def test_throttled_progress_with_zero_interval_publishes_every_advance() -> None:
    published: list[ProgressState] = []
    sink = ThrottledProgress(published.append, interval=0, clock=FakeClock())
    sink.phase("render", 10)
    sink.advance(2)
    sink.advance()
    assert [state.phases[-1].done for state in published] == [0, 2, 3]


def test_throttled_progress_counts_warnings_and_throttles_them() -> None:
    clock = FakeClock()
    published: list[ProgressState] = []
    sink = ThrottledProgress(published.append, interval=0.5, clock=clock)
    sink.phase("render", 10)
    sink.warn("x")
    sink.warn("y")
    assert sink.state.warnings == 2
    assert len(published) == 1
    clock.now += 0.5
    sink.warn("z")
    assert len(published) == 2
    assert published[-1].warnings == 3


def test_throttled_progress_publishes_nothing_once_cancelled() -> None:
    cancel = threading.Event()
    cancel.set()
    published: list[ProgressState] = []
    sink = ThrottledProgress(published.append, interval=0, clock=FakeClock(), cancel=cancel)
    sink.phase("render", 5)
    sink.advance()
    sink.warn("x")
    assert published == []
    assert sink.state == ProgressState((PhaseProgress("render", 5, 1),), 1)


def test_throttled_progress_ignores_an_advance_before_any_phase() -> None:
    published: list[ProgressState] = []
    sink = ThrottledProgress(published.append, interval=0, clock=FakeClock())
    sink.advance(3)
    assert published == []
    assert sink.state == ProgressState()


def test_throttled_progress_rejects_a_negative_interval() -> None:
    with pytest.raises(ValueError, match="interval"):
        ThrottledProgress(lambda state: None, interval=-0.1)


def test_throttled_progress_default_interval_is_fifty_milliseconds() -> None:
    assert PROGRESS_INTERVAL == 0.05


def test_render_progress_shows_label_counts_bar_and_percentage() -> None:
    text = render_progress(ProgressState((PhaseProgress("render", 2598, 1240),)))
    assert "Reading man pages" in text.plain
    assert "1240 / 2598" in text.plain
    assert "█" * 9 + "░" * 11 in text.plain
    assert " 47%" in text.plain
    styled = {text.plain[span.start : span.end]: span.style for span in text.spans}
    assert styled["█" * 9] == STYLE_ACCENT
    assert styled["░" * 11] == STYLE_SECONDARY


def test_render_progress_marks_earlier_phases_done_and_the_last_one_working() -> None:
    state = ProgressState((PhaseProgress("scan", None, 0), PhaseProgress("finalize", None, 0)))
    lines = render_progress(state).plain.splitlines()
    assert lines[0].startswith("Scanning the system")
    assert lines[0].endswith("done")
    assert lines[1].startswith("Finishing up")
    assert lines[1].endswith("working")


def test_render_progress_pads_labels_to_one_column() -> None:
    state = ProgressState((PhaseProgress("scan", None, 0), PhaseProgress("render", 4, 1)))
    first, second = render_progress(state).plain.splitlines()
    width = max(len(label) for label in PHASE_LABELS.values()) + 2
    assert first[width:] == "done"
    assert second[width:].startswith("1 / 4")


def test_render_progress_empty_total_is_full_and_overshoot_is_capped() -> None:
    zero = render_progress(ProgressState((PhaseProgress("write", 0, 0),))).plain
    assert "100%" in zero
    assert "█" * BAR_WIDTH in zero
    over = render_progress(ProgressState((PhaseProgress("write", 4, 9),))).plain
    assert "100%" in over
    assert "█" * BAR_WIDTH in over
    assert "░" not in over


def test_render_progress_shows_unknown_phase_names_raw() -> None:
    text = render_progress(ProgressState((PhaseProgress("mystery", None, 0),)))
    assert text.plain.startswith("mystery")


def test_render_progress_adds_a_warnings_line_only_when_there_are_warnings() -> None:
    phases = (PhaseProgress("render", 4, 1),)
    with_warnings = render_progress(ProgressState(phases, warnings=2)).plain.splitlines()
    assert with_warnings[-1] == "warnings: 2"
    assert len(with_warnings) == 2
    without = render_progress(ProgressState(phases)).plain.splitlines()
    assert len(without) == 1


def test_render_progress_empty_state_says_starting() -> None:
    text = render_progress(ProgressState())
    assert text.plain == "starting"
    assert text.style == STYLE_SECONDARY


def test_built_message_names_the_entry_count() -> None:
    assert built_message(REPORT) == "index built: 3 entries"


# --- LevaApp with the in-app build -------------------------------------------------------------


def make_paths(tmp_path: Path) -> LevaPaths:
    return LevaPaths(tmp_path, tmp_path / "config.toml", tmp_path / "logs")


def open_from(paths: LevaPaths) -> Callable[[], Library]:
    def open_library() -> Library:
        repo = Repository(open_readonly(paths.index_db))
        return Library(repo, Searcher(repo))

    return open_library


def swap_in(target: Path) -> None:
    """Write the fixture index beside `target` and swap it in, as the real builder does."""
    build_fixture_index(target.with_name("index.db.new")).replace(target)


def make_app(
    tmp_path: Path,
    builder: FakeBuilder | None,
    *,
    needs_build: bool = False,
    start: StartTarget = HOME_START,
    system_changed: bool = False,
    clock: FakeClock | None = None,
) -> LevaApp:
    paths = make_paths(tmp_path)
    return LevaApp(
        open_library=open_from(paths),
        clipboard=FakeClipboard(),
        builder=builder,
        start=start,
        paths=paths,
        needs_build=needs_build,
        system_changed=system_changed,
        debounce=0,
        status_duration=0,
        progress_interval=0,
        clock=clock or FakeClock(),
    )


async def until(pilot: Pilot[int], condition: Callable[[], bool]) -> None:
    """Pause until `condition` holds; bounded, never sleeps."""
    for _ in range(200):
        await pilot.pause()
        if condition():
            return
    raise AssertionError("condition not reached")


async def settle(app: LevaApp, pilot: Pilot[int]) -> None:
    """Wait for the build worker, then for the screens it triggers."""
    await pilot.pause()
    await app.workers.wait_for_complete()
    await pilot.pause()
    await pilot.pause()


def ingest_screen(app: LevaApp) -> IngestScreen:
    screen = app.screen
    assert isinstance(screen, IngestScreen)
    return screen


def screen_text(screen: IngestScreen, selector: str) -> str:
    return "\n".join(str(widget.render()) for widget in screen.query(selector).results(Static))


def footer_keys(app: LevaApp) -> list[str]:
    return [
        app.get_key_display(active.binding)
        for active in app.screen.active_bindings.values()
        if active.binding.show
    ]


def blur(app: LevaApp) -> None:
    """Take the focus off the search box so that `r` is a key and not text."""
    app.screen.set_focus(None)


async def press_r_twice(app: LevaApp, pilot: Pilot[int], clock: FakeClock) -> None:
    await pilot.press("r")
    clock.now += 1.0
    await pilot.press("r")


async def test_first_run_builds_then_opens_the_home(tmp_path: Path) -> None:
    gate = threading.Event()
    builder = FakeBuilder(
        [REPORT],
        script=lambda sink: sink.phase("scan", None),
        on_success=swap_in,
        gate=gate,
    )
    app = make_app(tmp_path, builder, needs_build=True)
    async with app.run_test(size=MEDIUM) as pilot:
        await pilot.pause()
        screen = ingest_screen(app)
        assert screen.header.tagline == FIRST_RUN_TAGLINE
        assert screen.running
        assert app.library is None
        gate.set()
        await settle(app, pilot)
        assert isinstance(app.screen, SearchScreen)
        assert app.library is not None
        assert app.screen.status.message == "index built: 3 entries"
        assert app.screen.status.tone == "success"
    target, cancel = builder.calls[0]
    assert target == make_paths(tmp_path).index_db
    assert isinstance(cancel, threading.Event)


async def test_first_run_routes_to_the_start_card(tmp_path: Path) -> None:
    builder = FakeBuilder([REPORT], on_success=swap_in)
    app = make_app(tmp_path, builder, needs_build=True, start=StartTarget("query", "tar"))
    async with app.run_test(size=MEDIUM) as pilot:
        await settle(app, pilot)
        assert isinstance(app.screen, CardScreen)
        assert app.screen.card.entry.name == "tar"
        await pilot.press("escape")
        await pilot.pause()
        assert isinstance(app.screen, SearchScreen)


@pytest.mark.parametrize(
    "failure",
    [
        IngestError("man pages unreadable", hint="run leva doctor"),
        ContentError("curated content invalid", hint="run leva doctor"),
    ],
    ids=["ingest", "content"],
)
async def test_failed_first_build_shows_the_error_and_a_retry_works(
    tmp_path: Path, failure: IngestError | ContentError
) -> None:
    clock = FakeClock()
    builder = FakeBuilder([failure, REPORT], on_success=swap_in)
    app = make_app(tmp_path, builder, needs_build=True, clock=clock)
    async with app.run_test(size=MEDIUM) as pilot:
        await settle(app, pilot)
        screen = ingest_screen(app)
        assert not screen.running
        assert screen.error is failure
        shown = screen_text(screen, "#ingest-error")
        assert failure.message in shown
        assert "run leva doctor" in shown
        assert screen.status.message == f"{failure.message}: run leva doctor"
        assert screen.status.tone == "error"
        assert len(screen.query(HeaderBox)) == 1
        assert len(screen.query(FooterBar)) == 1
        assert app.library is None
        await pilot.press("escape")
        await pilot.pause()
        assert app.screen is screen
        await press_r_twice(app, pilot, clock)
        await settle(app, pilot)
        assert len(builder.calls) == 2
        assert isinstance(app.screen, SearchScreen)
        assert app.library is not None


async def test_rebuild_replaces_the_library_and_closes_the_old_one(tmp_path: Path) -> None:
    clock = FakeClock()
    gate = threading.Event()
    builder = FakeBuilder([REPORT], on_success=swap_in, gate=gate)
    build_fixture_index(make_paths(tmp_path).index_db)
    app = make_app(tmp_path, builder, clock=clock)
    async with app.run_test(size=MEDIUM) as pilot:
        await pilot.pause()
        old = app.library
        assert old is not None
        blur(app)
        await press_r_twice(app, pilot, clock)
        await pilot.pause()
        assert ingest_screen(app).header.tagline == REBUILD_TAGLINE
        gate.set()
        await settle(app, pilot)
        assert isinstance(app.screen, SearchScreen)
        assert app.library is not None
        assert app.library is not old
        with pytest.raises(IndexUnavailableError):
            old.search("zz")
        assert app.library.search("tar")


async def test_failed_rebuild_goes_back_with_escape_and_keeps_the_old_library(
    tmp_path: Path,
) -> None:
    clock = FakeClock()
    builder = FakeBuilder([IngestError("cannot write index", hint="check the disk")])
    build_fixture_index(make_paths(tmp_path).index_db)
    app = make_app(tmp_path, builder, clock=clock)
    async with app.run_test(size=MEDIUM) as pilot:
        await pilot.pause()
        old = app.library
        assert old is not None
        blur(app)
        await press_r_twice(app, pilot, clock)
        await settle(app, pilot)
        screen = ingest_screen(app)
        assert screen.error is not None
        await pilot.press("escape")
        await pilot.pause()
        assert isinstance(app.screen, SearchScreen)
        assert app.library is old
        assert old.search("tar")


async def test_keys_that_would_leave_a_running_build_are_disabled(tmp_path: Path) -> None:
    gate = threading.Event()
    builder = FakeBuilder([REPORT], on_success=swap_in, gate=gate)
    app = make_app(tmp_path, builder, needs_build=True)
    async with app.run_test(size=MEDIUM) as pilot:
        await pilot.pause()
        screen = ingest_screen(app)
        shown = footer_keys(app)
        assert "/" not in shown
        assert "?" not in shown
        await pilot.press("slash", "question_mark", "escape", "r", "r")
        await pilot.pause()
        assert app.screen is screen
        assert len(builder.calls) == 1
        gate.set()
        await settle(app, pilot)
        assert isinstance(app.screen, SearchScreen)


async def test_progress_lines_follow_the_build(tmp_path: Path) -> None:
    def script(sink: ProgressSink) -> None:
        sink.phase("render", 4)
        sink.advance(2)

    gate = threading.Event()
    builder = FakeBuilder([REPORT], on_success=swap_in, gate=gate, script=script)
    app = make_app(tmp_path, builder, needs_build=True)
    async with app.run_test(size=MEDIUM) as pilot:
        await pilot.pause()
        screen = ingest_screen(app)
        await until(pilot, lambda: "2 / 4" in screen_text(screen, "#ingest-progress"))
        assert "Reading man pages" in screen_text(screen, "#ingest-progress")
        assert screen.progress.phases == (PhaseProgress("render", 4, 2),)
        assert "Everything stays on this Mac." in screen_text(screen, "#ingest-note")
        gate.set()
        await settle(app, pilot)


async def test_quit_cancels_the_running_build(tmp_path: Path) -> None:
    builder = FakeBuilder([REPORT], on_success=swap_in, gate=threading.Event())
    app = make_app(tmp_path, builder, needs_build=True)
    async with app.run_test(size=MEDIUM) as pilot:
        await pilot.pause()
        screen = ingest_screen(app)
        await pilot.press("q")
    assert app.return_value == 0
    assert builder.cancelled.wait(5)
    assert screen.error is None or screen.error.message == "build cancelled"


async def test_system_changed_hint_is_shown_on_the_home(tmp_path: Path) -> None:
    build_fixture_index(make_paths(tmp_path).index_db)
    builder = FakeBuilder([REPORT])
    app = make_app(tmp_path, builder, system_changed=True)
    async with app.run_test(size=MEDIUM) as pilot:
        await pilot.pause()
        assert isinstance(app.screen, SearchScreen)
        assert app.screen.status.message == SYSTEM_CHANGED_HINT
        assert app.screen.status.tone == "hint"
    assert SYSTEM_CHANGED_HINT == "system changed: press r twice to rebuild"


async def test_no_system_change_leaves_the_status_empty(tmp_path: Path) -> None:
    build_fixture_index(make_paths(tmp_path).index_db)
    app = make_app(tmp_path, FakeBuilder([REPORT]))
    async with app.run_test(size=MEDIUM) as pilot:
        await pilot.pause()
        assert isinstance(app.screen, SearchScreen)
        assert app.screen.status.message == ""


async def test_system_changed_without_a_builder_shows_no_hint(tmp_path: Path) -> None:
    build_fixture_index(make_paths(tmp_path).index_db)
    app = make_app(tmp_path, None, system_changed=True)
    async with app.run_test(size=MEDIUM) as pilot:
        await pilot.pause()
        assert isinstance(app.screen, SearchScreen)
        assert app.screen.status.message == ""


async def test_size_guard_stays_on_top_when_the_build_finishes(tmp_path: Path) -> None:
    gate = threading.Event()
    builder = FakeBuilder([REPORT], on_success=swap_in, gate=gate)
    app = make_app(tmp_path, builder, needs_build=True)
    async with app.run_test(size=MEDIUM) as pilot:
        await pilot.pause()
        await pilot.resize_terminal(50, 20)
        await pilot.pause()
        assert isinstance(app.screen, NarrowScreen)
        gate.set()
        await settle(app, pilot)
        assert isinstance(app.screen, NarrowScreen)
        assert sum(isinstance(screen, NarrowScreen) for screen in app.screen_stack) == 1
        await pilot.resize_terminal(*MEDIUM)
        await pilot.pause()
        assert isinstance(app.screen, SearchScreen)
        assert app.library is not None


async def test_rebuild_keys_do_nothing_under_the_size_guard(tmp_path: Path) -> None:
    clock = FakeClock()
    build_fixture_index(make_paths(tmp_path).index_db)
    builder = FakeBuilder([REPORT], on_success=swap_in)
    app = make_app(tmp_path, builder, clock=clock)
    async with app.run_test(size=MEDIUM) as pilot:
        await pilot.pause()
        await pilot.resize_terminal(50, 20)
        await pilot.pause()
        assert isinstance(app.screen, NarrowScreen)
        await press_r_twice(app, pilot, clock)
        await pilot.pause()
        assert isinstance(app.screen, NarrowScreen)
        assert builder.calls == []


async def test_rebuild_without_a_builder_still_reports_unavailable(tmp_path: Path) -> None:
    clock = FakeClock()
    build_fixture_index(make_paths(tmp_path).index_db)
    app = make_app(tmp_path, None, clock=clock)
    async with app.run_test(size=MEDIUM) as pilot:
        await pilot.pause()
        blur(app)
        await press_r_twice(app, pilot, clock)
        await pilot.pause()
        assert isinstance(app.screen, SearchScreen)
        assert app.screen.status.message == "rebuild unavailable: run leva --rebuild"


async def test_cancel_is_idempotent_and_sets_the_token(tmp_path: Path) -> None:
    builder = FakeBuilder([REPORT], on_success=swap_in, gate=threading.Event())
    app = make_app(tmp_path, builder, needs_build=True)
    async with app.run_test(size=MEDIUM) as pilot:
        await pilot.pause()
        screen = ingest_screen(app)
        screen.cancel()
        screen.cancel()
        _, cancel = builder.calls[0]
        assert cancel is not None
        assert cancel.is_set()
        await app.workers.wait_for_complete()
        await pilot.pause()


def report_a_real_sized_render(sink: ProgressSink) -> None:
    sink.phase("scan", None)
    sink.phase("render", 2598)
    sink.advance(1240)


async def test_a_progress_line_is_cut_with_an_ellipsis_at_60_columns_not_wrapped(
    tmp_path: Path,
) -> None:
    builder = FakeBuilder([REPORT], script=report_a_real_sized_render, gate=threading.Event())
    app = make_app(tmp_path, builder, needs_build=True)
    async with app.run_test(size=(60, 12)) as pilot:
        screen = ingest_screen(app)
        await until(pilot, lambda: any(phase.done == 1240 for phase in screen.progress.phases))
        await pilot.pause()

        shown = screen.query_one("#ingest-progress", Static)
        assert shown.size.height == len(render_progress(screen.progress).plain.splitlines())
        assert "…" in shown.render_line(1).text
