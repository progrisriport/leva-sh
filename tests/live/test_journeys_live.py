"""The real app over this Mac's real index, driven like a user: keys, journeys, CLI forms (T-12.3).

TUI journeys run `LevaApp` under `Pilot` over the session index of `real_index` (read only) with a
`FakeClipboard`; the first launch and the rebuild build into their own temp home. CLI journeys run
the installed `leva` console script in a subprocess. Entries are picked by kind from the index, so
no test names a command that may not exist on another Mac.
"""

from __future__ import annotations

import os
import re
import shutil
import sqlite3
import subprocess
import sys
import time
from collections.abc import Callable, Iterator
from contextlib import closing
from dataclasses import dataclass
from functools import partial
from pathlib import Path
from typing import Final

import pytest
from textual import events
from textual.content import Content
from textual.pilot import Pilot
from textual.widget import Widget
from textual.widgets import Input, Static

import leva
from leva.cli._wiring import open_library
from leva.clipboard import FakeClipboard
from leva.ingest import IndexBuilder
from leva.library import Card, Library
from leva.model import Example
from leva.paths import LevaPaths
from leva.placeholders import to_plain
from leva.tui import LevaApp, StartTarget
from leva.tui.screens import (
    AboutScreen,
    CardScreen,
    HelpScreen,
    IngestScreen,
    NarrowScreen,
    SearchScreen,
)
from leva.tui.screens.help import NO_MATCH
from leva.tui.screens.ingest import Builder
from leva.tui.screens.narrow import NARROW_TEXT
from leva.tui.screens.search import NO_MATCH_HINT
from leva.tui.widgets import (
    NOT_EXPLAINED,
    ONLY_INSTALLED,
    TAB_IDS,
    CardView,
    Crumb,
    ManualView,
    ResultList,
    StatusLine,
    crumb_labels,
    result_tag,
)
from tests.live.conftest import LiveIndex
from tests.support.tui import MEDIUM, WIDE, type_text

VERSION: Final = "9.9.9-test"
HOME_START: Final = StartTarget("search", "")
SINGLE_PANE: Final = (80, 24)
NARROW_COLUMNS: Final = (60, 24)
BUILD_TIMEOUT: Final = 280.0
CLI_TIMEOUT: Final = 240
LEVA: Final = str(Path(sys.executable).with_name("leva"))

WEAK_CANDIDATES: Final = (
    "list running processes",
    "find text in files",
    "copy files",
    "show disk space",
    "network",
    "compress a folder",
    "file",
    "process",
    "text",
    "list",
)
SYMBOLS: Final = ("[", "-la", '"', "*", "(", "a&&b", "%", "\\")
TLDR_LABEL_PREFIX: Final = "from tldr"


# --------------------------------------------------------------------------------------------
# the index of this Mac: entries picked by kind
# --------------------------------------------------------------------------------------------


@dataclass(frozen=True)
class Picks:
    """Names of one entry per kind in the session index; None when this Mac has none."""

    curated: str | None
    tldr_only: str | None
    man_only: str | None
    builtin: str | None
    homebrew: str | None
    other: str | None
    bare: str | None
    entries: int


_UNIQUE = "(SELECT COUNT(*) FROM entry y WHERE y.name = e.name) = 1"
_TLDR = "EXISTS (SELECT 1 FROM example x WHERE x.entry_id = e.id AND x.source = 'tldr')"
_ANY_EXAMPLE = "EXISTS (SELECT 1 FROM example x WHERE x.entry_id = e.id)"
_KINDS: Final = {
    "curated": "e.name = 'tar' AND e.curated = 1",
    "tldr_only": f"e.curated = 0 AND e.has_man = 0 AND e.kind = 'executable' AND {_TLDR}",
    "man_only": "e.kind = 'manpage' AND e.curated = 0",
    "builtin": "e.kind = 'builtin' AND e.curated = 0",
    "homebrew": "e.origin = 'homebrew' AND e.kind = 'executable' AND e.curated = 0",
    "other": "e.origin = 'other' AND e.kind = 'executable' AND e.curated = 0",
    "bare": f"e.has_man = 0 AND e.curated = 0 AND e.kind = 'executable' AND NOT {_ANY_EXAMPLE}",
}


def _pick(conn: sqlite3.Connection, where: str) -> str | None:
    row = conn.execute(
        f"SELECT e.name FROM entry e WHERE {where} AND {_UNIQUE} AND e.name GLOB '[a-z]*' "  # noqa: S608 - `where` is a module constant
        "ORDER BY e.name LIMIT 1"
    ).fetchone()
    return None if row is None else str(row[0])


def _readonly(index: Path) -> sqlite3.Connection:
    return sqlite3.connect(f"file:{index}?mode=ro", uri=True)


@pytest.fixture(scope="session")
def picks(real_index: LiveIndex) -> Picks:
    """One entry name per kind, chosen deterministically (`ORDER BY name`)."""
    with closing(_readonly(real_index.path)) as conn:
        names = {kind: _pick(conn, where) for kind, where in _KINDS.items()}
        known_other = conn.execute(
            "SELECT e.name FROM entry e WHERE e.origin = 'other' AND e.kind = 'executable' "  # noqa: S608 - constants only
            f"AND e.name IN ('node', 'docker', 'kubectl') AND {_UNIQUE} "
            "ORDER BY e.name LIMIT 1"
        ).fetchone()
        entries = int(conn.execute("SELECT COUNT(*) FROM entry").fetchone()[0])
    if known_other is not None:
        names["other"] = str(known_other[0])
    return Picks(entries=entries, **names)


def need(name: str | None, kind: str) -> str:
    """Return `name`, or skip the test when this Mac has no entry of `kind`."""
    if name is None:
        pytest.skip(f"this Mac has no {kind} entry in its index")
    return name


@pytest.fixture(scope="session")
def home(real_index: LiveIndex) -> Path:
    """The `LEVA_HOME` of the shared index; read only, never rebuilt."""
    return real_index.path.parent


@pytest.fixture(scope="session")
def library(home: Path) -> Iterator[Library]:
    """A library over the real index, for tests that must know what the app should show."""
    opened = open_library(home / "index.db")
    yield opened
    opened.close()


# --------------------------------------------------------------------------------------------
# helpers: the app, the screens and what they show
# --------------------------------------------------------------------------------------------


def make_app(
    home: Path,
    start: StartTarget = HOME_START,
    clipboard: FakeClipboard | None = None,
    *,
    builder: Builder | None = None,
    needs_build: bool = False,
) -> LevaApp:
    """The app of the CLI wiring over `home`, with zero debounce, a fixed clock, no auto-clear."""
    paths = LevaPaths.resolve({"LEVA_HOME": str(home)}, home)
    return LevaApp(
        partial(open_library, paths.index_db),
        FakeClipboard() if clipboard is None else clipboard,
        builder,
        start,
        paths,
        needs_build,
        debounce=0,
        status_duration=0,
        clock=lambda: 0.0,
        progress_interval=0,
        version=VERSION,
    )


def plain(markup: object) -> str:
    """The text of a box title or subtitle as shown (Textual returns it as markup, `[` escaped)."""
    return Content.from_markup(str(markup or "")).plain


def status_of(app: LevaApp) -> StatusLine:
    return app.screen.query_one(StatusLine)


def text_of(app: LevaApp, selector: str) -> str:
    return str(app.screen.query_one(selector, Static).content)


def card_view(app: LevaApp) -> CardView:
    assert isinstance(app.screen, CardScreen)
    return app.screen.query_one(CardView)


def results_of(app: LevaApp) -> ResultList:
    assert isinstance(app.screen, SearchScreen)
    return app.screen.query_one("#results", ResultList)


def current_card(app: LevaApp) -> Card:
    assert isinstance(app.screen, CardScreen)
    return app.screen.card


def lead_text(card: Card) -> str | None:
    """What UX.md §3.2 / D-082 say the explanation line of an own-page card shows (None: hidden)."""
    if card.explain:
        return card.explain
    if card.entry.curated:
        return None
    if card.sections:
        return NOT_EXPLAINED
    return None if card.examples else ONLY_INSTALLED


async def search(pilot: Pilot[None], query: str) -> None:
    """Type `query` into the home search box."""
    await type_text(pilot, query)
    await pilot.pause()


async def open_first(pilot: Pilot[None], query: str) -> None:
    """Type `query` and open the first result with Enter."""
    await search(pilot, query)
    await pilot.press("enter")
    await pilot.pause()


async def press(pilot: Pilot[None], *keys: str) -> None:
    await pilot.press(*keys)
    await pilot.pause()


async def wheel(pilot: Pilot[None], widget: Widget) -> None:
    """Turn the mouse wheel down over the middle of `widget`, as a terminal reports it."""
    x, y = widget.region.center
    widget.post_message(
        events.MouseScrollDown(widget, x, y, 0, 1, 0, False, False, False, screen_x=x, screen_y=y)
    )
    await pilot.pause()


async def until(pilot: Pilot[None], condition: Callable[[], bool], what: str) -> None:
    """Poll `condition` until the build deadline; a real build is the only acceptable wait."""
    deadline = time.monotonic() + BUILD_TIMEOUT
    while not condition() and time.monotonic() < deadline:
        await pilot.pause(0.1)
    assert condition(), f"timed out waiting for {what}"


def shown_tabs(card: Card) -> list[str]:
    """The tabs a card has content for (D-082: Overview always, the others when not empty)."""
    content = {
        "examples": card.examples,
        "subcommands": card.subcommands,
        "related": card.related,
        "manual": card.sections,
    }
    return ["overview", *(tab for tab in TAB_IDS[1:] if content[tab])]


# --------------------------------------------------------------------------------------------
# 1. first launch and index build
# --------------------------------------------------------------------------------------------


@pytest.mark.timeout(300)
async def test_first_launch_builds_the_index_then_opens_the_home(
    tmp_path: Path, real_builder: IndexBuilder
) -> None:
    app = make_app(tmp_path, builder=real_builder, needs_build=True)
    async with app.run_test(size=WIDE) as pilot:
        await pilot.pause()
        assert isinstance(app.screen, IngestScreen)
        assert app.screen.header.border_title == "Leva"
        assert app.screen.header.tagline == "Building your local index (first run only)"

        await until(pilot, lambda: isinstance(app.screen, SearchScreen), "the home after the build")
        await pilot.pause()

        built = status_of(app)
        assert built.tone == "success"
        match = re.fullmatch(r"index built: (\d+) entries", built.message)
        assert match is not None, built.message
        assert int(match.group(1)) == app.library.stats().entries > 3000  # type: ignore[union-attr]  # set once built
        assert text_of(app, "#legend").startswith("[homebrew]")
    assert (tmp_path / "index.db").stat().st_size > 0


@pytest.mark.timeout(300)
async def test_the_progress_of_the_first_build_is_listed_by_phase(
    tmp_path: Path, real_builder: IndexBuilder
) -> None:
    app = make_app(tmp_path, builder=real_builder, needs_build=True)
    async with app.run_test(size=MEDIUM) as pilot:
        seen: list[str] = []
        deadline = time.monotonic() + BUILD_TIMEOUT
        while isinstance(app.screen, IngestScreen) and time.monotonic() < deadline:
            seen = [phase.name for phase in app.screen.progress.phases]
            await pilot.pause(0.1)
        await until(pilot, lambda: isinstance(app.screen, SearchScreen), "the home")
        assert seen[:2] == ["scan", "render"]


# --------------------------------------------------------------------------------------------
# 2-8. search
# --------------------------------------------------------------------------------------------


@pytest.mark.parametrize("size", [WIDE, SINGLE_PANE])
async def test_search_by_name_opens_the_curated_card(
    home: Path, picks: Picks, size: tuple[int, int]
) -> None:
    name = need(picks.curated, "curated")
    async with make_app(home).run_test(size=size) as pilot:
        await search(pilot, name)
        first = results_of(pilot.app).highlighted_result
        assert first is not None
        assert first.name == name

        await press(pilot, "enter")

        view = card_view(pilot.app)
        assert plain(view.border_title) == name
        assert plain(view.border_subtitle) == "[curated]"
        assert text_of(pilot.app, "#lead") != ""


async def test_search_by_intent_shows_the_via_line(home: Path) -> None:
    async with make_app(home).run_test(size=WIDE) as pilot:
        await search(pilot, "compress a folder")

        top = results_of(pilot.app).results[:3]
        hits = [item for item in top if item.name in {"tar", "zip", "ditto"}]
        assert hits, [item.name for item in top]
        assert all(item.via for item in hits)
        rows = results_of(pilot.app)
        prompts = [str(rows.get_option_at_index(i).prompt) for i in range(len(top))]
        assert any("via: " in prompt for prompt in prompts)


async def test_a_typing_mistake_still_finds_the_command(home: Path) -> None:
    async with make_app(home).run_test(size=WIDE) as pilot:
        await search(pilot, "grpe")  # a swap: optimal string alignment distance 1 (D-050)

        names = [item.name for item in results_of(pilot.app).results]
        assert "grep" in names


async def test_no_result_says_so_and_names_the_nearest(home: Path) -> None:
    async with make_app(home).run_test(size=WIDE) as pilot:
        await search(pilot, "zzqqxxyy")

        nomatch = pilot.app.screen.query_one("#nomatch", Static)
        assert nomatch.display is True
        assert results_of(pilot.app).display is False
        lines = str(nomatch.content).splitlines()
        assert lines[0] == f'No match for "zzqqxxyy". {NO_MATCH_HINT}'
        assert lines[1].startswith("Nearest: ")

        await press(pilot, "enter")
        assert isinstance(pilot.app.screen, SearchScreen)


@pytest.mark.parametrize("symbols", SYMBOLS)
async def test_symbols_in_the_search_box_never_crash(home: Path, symbols: str) -> None:
    async with make_app(home).run_test(size=WIDE) as pilot:
        await search(pilot, symbols)

        screen = pilot.app.screen
        assert isinstance(screen, SearchScreen)
        assert screen.query_text == symbols
        showing = results_of(pilot.app).display
        assert showing != screen.query_one("#nomatch").display
        await press(pilot, "enter")  # a result opens, or nothing happens


async def test_very_long_text_keeps_one_line_in_the_box(home: Path) -> None:
    text = ("list the files " * 40)[:500]
    async with make_app(home).run_test(size=WIDE) as pilot:
        box = pilot.app.screen.query_one("#query", Input)
        height = box.size.height

        box.value = text
        await pilot.pause()

        assert box.size.height == height
        assert box.value == text
        shown = results_of(pilot.app).display or pilot.app.screen.query_one("#nomatch").display
        assert shown is True


async def test_weak_results_wait_behind_a_more_row(home: Path, library: Library) -> None:
    query = next((q for q in WEAK_CANDIDATES if any(r.weak for r in library.search(q, 50))), None)
    if query is None:
        pytest.skip("no candidate query produced weak results on this Mac")
    async with make_app(home).run_test(size=WIDE) as pilot:
        await search(pilot, query)
        rows = results_of(pilot.app)
        strong = len(rows.results)
        assert rows.option_count == strong + 1
        label = str(rows.get_option_at_index(strong).prompt)
        assert re.fullmatch(r"\d+ more, less likely", label)
        hidden = int(label.split()[0])

        await press(pilot, *["down"] * strong)
        await press(pilot, "enter")

        assert isinstance(pilot.app.screen, SearchScreen)
        assert len(rows.results) == strong + hidden
        assert rows.option_count == strong + hidden


async def test_the_result_list_moves_by_key_when_it_has_the_focus(home: Path) -> None:
    async with make_app(home).run_test(size=WIDE) as pilot:
        await search(pilot, "file")
        rows = results_of(pilot.app)
        count = len(rows.results)
        assert count > 5

        await press(pilot, "pagedown")  # priority binding: works from the box too
        assert rows.highlighted is not None
        assert rows.highlighted > 0
        await press(pilot, "pageup")
        assert rows.highlighted == 0

        await press(pilot, "tab")
        assert pilot.app.focused is rows
        for last, first in (("G", "g"), ("end", "home")):
            await press(pilot, last)
            assert rows.highlighted == count - 1
            await press(pilot, first)
            assert rows.highlighted == 0
        await press(pilot, "j", "j", "k")
        assert rows.highlighted == 1
        await press(pilot, "down", "up", "enter")
        assert current_card(pilot.app).entry.name == rows.results[1].name


async def test_a_click_on_a_result_opens_its_card_and_recent_remembers_it(home: Path) -> None:
    async with make_app(home).run_test(size=WIDE) as pilot:
        await search(pilot, "tar")
        await pilot.click("#results", offset=(3, 1))  # inside the box border
        await pilot.pause()
        assert current_card(pilot.app).entry.name == "tar"

        await press(pilot, "escape")
        pilot.app.screen.query_one("#query", Input).value = ""  # Recent shows on an empty query
        await pilot.pause()
        recent = pilot.app.screen.query_one("#recent", ResultList)
        assert recent.display is True
        assert [item.name for item in recent.results] == ["tar"]
        await pilot.click("#recent", offset=(3, 1))
        await pilot.pause()
        assert current_card(pilot.app).entry.name == "tar"


async def test_a_click_on_a_try_query_fills_the_search(home: Path) -> None:
    async with make_app(home).run_test(size=WIDE) as pilot:
        await pilot.click("#try", offset=(2, 0))
        await pilot.pause()

        screen = pilot.app.screen
        assert isinstance(screen, SearchScreen)
        assert screen.query_text == "compress a folder"
        assert results_of(pilot.app).results
        assert pilot.app.focused is screen.query_one("#query")


async def test_a_click_on_a_related_command_opens_its_card(
    home: Path, related_present: Related
) -> None:
    case = related_present
    async with make_app(home, StartTarget("query", case.parent)).run_test(size=WIDE) as pilot:
        await press(pilot, "4")
        await pilot.click("#related-list", offset=(2, case.index))
        await pilot.pause()

        assert current_card(pilot.app).entry.name == case.target


async def test_the_wheel_scrolls_the_overview_and_the_manual(home: Path) -> None:
    async with make_app(home, StartTarget("query", "tar")).run_test(size=SINGLE_PANE) as pilot:
        body = pilot.app.screen.query_one("#overview-body")
        await wheel(pilot, body)
        assert body.scroll_y > 0

        await press(pilot, "m")
        manual = pilot.app.screen.query_one(ManualView)
        await wheel(pilot, manual)
        assert manual.scroll_y > 0


# --------------------------------------------------------------------------------------------
# 9-10. the card: tabs and the overview
# --------------------------------------------------------------------------------------------


async def test_tabs_by_number_by_arrows_and_letters_and_by_click(
    home: Path, library: Library
) -> None:
    card = library.open("git")
    assert card is not None
    tabs = shown_tabs(card)
    assert tabs == list(TAB_IDS), "git is the card with all five tabs"
    async with make_app(home, StartTarget("query", "git")).run_test(size=WIDE) as pilot:
        view = card_view(pilot.app)
        assert view.active_tab == "overview"

        for number, tab in enumerate(TAB_IDS, start=1):
            await press(pilot, str(number))
            assert view.active_tab == tab

        for forward in ("l", "right"):
            await press(pilot, "1")
            for tab in tabs[1:]:
                await press(pilot, forward)
                assert view.active_tab == tab
            await press(pilot, forward)
            assert view.active_tab == "overview", "the last tab wraps to the first"
        for backward in ("h", "left"):
            await press(pilot, "1", backward)
            assert view.active_tab == "manual", "the first tab wraps to the last"

        await press(pilot, "1", "m")
        assert view.active_tab == "manual"

        await pilot.click("#--content-tab-examples")
        await pilot.pause()
        assert view.active_tab == "examples"


async def test_a_card_without_content_hides_its_tabs_and_their_keys(
    home: Path, picks: Picks
) -> None:
    name = need(picks.bare, "bare executable")
    async with make_app(home, StartTarget("query", name)).run_test(size=WIDE) as pilot:
        view = card_view(pilot.app)
        for key in ("2", "3", "4", "5", "m", "l", "h", "right", "left"):
            await press(pilot, key)
            assert view.active_tab == "overview", key


async def test_the_overview_scrolls_by_page_and_end_and_selects_examples(home: Path) -> None:
    async with make_app(home, StartTarget("query", "tar")).run_test(size=SINGLE_PANE) as pilot:
        body = pilot.app.screen.query_one("#overview-body")
        view = card_view(pilot.app)
        assert body.max_scroll_y > 0, "the card must not fit, or this proves nothing"

        await press(pilot, "pagedown")
        assert 0 < body.scroll_y <= body.size.height
        await press(pilot, "pageup")
        assert body.scroll_y == 0
        for down, up in (("end", "home"), ("G", "g")):
            await press(pilot, down)
            assert body.scroll_y == body.max_scroll_y
            await press(pilot, up)
            assert body.scroll_y == 0

        first = view.selected_example
        await press(pilot, "down")
        second = view.selected_example
        await press(pilot, "j")
        third = view.selected_example
        assert len({first, second, third}) == 3, "down and j must each move to a new example"
        await press(pilot, "k")
        assert view.selected_example == second
        await press(pilot, "up")
        assert view.selected_example == first


# --------------------------------------------------------------------------------------------
# 11. copy
# --------------------------------------------------------------------------------------------


def one_line(text: str) -> str:
    """What the status line shows of `text`: whitespace runs collapsed."""
    return " ".join(text.split())


def copied(example: Example) -> tuple[str, str]:
    """The tone and text of the status line after copying `example` (D-065)."""
    command = one_line(to_plain(example.cmd))
    if example.danger is None:
        return "success", f"copied: {command}"
    return "caution", f"copied (danger): {command}"


def shown_status(app: LevaApp) -> tuple[str | None, str]:
    status = status_of(app)
    return status.tone, status.message


@pytest.mark.parametrize("size", [WIDE, SINGLE_PANE])
async def test_c_and_enter_copy_the_plain_command_of_a_curated_example(
    home: Path, size: tuple[int, int]
) -> None:
    clipboard = FakeClipboard()
    async with make_app(home, StartTarget("query", "tar"), clipboard).run_test(size=size) as pilot:
        card = current_card(pilot.app)
        first, second = (to_plain(item.cmd) for item in card.examples[:2])

        await press(pilot, "c")
        assert clipboard.history == (first,)
        assert shown_status(pilot.app) == copied(card.examples[0])

        await press(pilot, "down", "enter")
        assert clipboard.history == (first, second)
        assert shown_status(pilot.app) == copied(card.examples[1])


async def test_a_click_on_an_example_copies_it(home: Path) -> None:
    clipboard = FakeClipboard()
    async with make_app(home, StartTarget("query", "tar"), clipboard).run_test(size=WIDE) as pilot:
        example = current_card(pilot.app).examples[0]
        await press(pilot, "down")

        await pilot.click("#overview-examples", offset=(2, 0))
        await pilot.pause()

        assert clipboard.history == (to_plain(example.cmd),)
        assert shown_status(pilot.app) == copied(example)


async def test_a_dangerous_example_is_copied_with_a_caution(home: Path, library: Library) -> None:
    card = library.open("rm")
    assert card is not None
    index = next(i for i, item in enumerate(card.examples) if item.danger)
    wanted = to_plain(card.examples[index].cmd)
    clipboard = FakeClipboard()
    async with make_app(home, StartTarget("query", "rm"), clipboard).run_test(size=WIDE) as pilot:
        await press(pilot, "2", *["down"] * index)
        shown = pilot.app.screen.query_one("#examples-list")
        assert f"[danger] {card.examples[index].danger}" in str(
            shown.get_option_at_index(index).prompt  # type: ignore[attr-defined]  # an OptionList
        )

        await press(pilot, "c")

        assert clipboard.history == (wanted,)
        assert shown_status(pilot.app) == ("caution", one_line(f"copied (danger): {wanted}"))


async def test_a_tldr_example_copies_too(home: Path, picks: Picks) -> None:
    name = need(picks.tldr_only, "tldr-only")
    clipboard = FakeClipboard()
    async with make_app(home, StartTarget("query", name), clipboard).run_test(size=WIDE) as pilot:
        card = current_card(pilot.app)
        assert card.examples[0].source == "tldr"

        await press(pilot, "c")

        assert clipboard.history == (to_plain(card.examples[0].cmd),)
        assert shown_status(pilot.app) == copied(card.examples[0])


async def test_a_failing_clipboard_says_so(home: Path) -> None:
    clipboard = FakeClipboard(fail=True)
    async with make_app(home, StartTarget("query", "tar"), clipboard).run_test(size=WIDE) as pilot:
        await press(pilot, "c")

        status = status_of(pilot.app)
        assert (status.tone, status.message) == ("error", "clipboard unavailable")
        assert clipboard.history == ()


async def test_c_without_an_example_only_hints(home: Path, picks: Picks) -> None:
    name = need(picks.bare, "bare executable")
    clipboard = FakeClipboard()
    async with make_app(home, StartTarget("query", name), clipboard).run_test(size=WIDE) as pilot:
        await press(pilot, "c")

        status = status_of(pilot.app)
        assert (status.tone, status.message) == ("hint", "no example selected")
        assert clipboard.history == ()


# --------------------------------------------------------------------------------------------
# 12-14. related commands, subcommands and history
# --------------------------------------------------------------------------------------------


@dataclass(frozen=True)
class Related:
    """A card and the position of one of its related commands, with that command's card name."""

    parent: str
    index: int
    name: str
    target: str | None


@pytest.fixture(scope="session")
def related_present(home: Path, library: Library) -> Related:
    """The first curated card whose related list names a command that has an entry."""
    with closing(_readonly(home / "index.db")) as conn:
        names = [
            str(row[0])
            for row in conn.execute(
                f"SELECT e.name FROM entry e WHERE e.curated = 1 AND {_UNIQUE} "  # noqa: S608 - constant
                "ORDER BY e.name"
            )
        ]
    for parent in names:
        card = library.open(parent)
        for index, name in enumerate(() if card is None else card.related):
            target = library.open(name)
            if target is not None and target.entry.name != parent:
                return Related(parent, index, name, target.entry.name)
    pytest.skip("no curated card has a related command with an entry")


DANGLING: Final = "no-such-command"


@pytest.fixture
def dangling_home(copied_home: Path) -> Related:
    """A private copy of the index where `tar` also lists a related name that has no entry."""
    with closing(sqlite3.connect(copied_home / "index.db")) as conn:
        entry_id = conn.execute("SELECT id FROM entry WHERE name = 'tar'").fetchone()[0]
        order = conn.execute(
            "SELECT COALESCE(MAX(ord), -1) + 1 FROM related WHERE entry_id = ?", (entry_id,)
        ).fetchone()[0]
        conn.execute(
            "INSERT INTO related (entry_id, ord, name) VALUES (?, ?, ?)",
            (entry_id, order, DANGLING),
        )
        conn.commit()
    return Related("tar", order, DANGLING, None)


def crumbs_of(app: LevaApp) -> list[str]:
    return [str(crumb.content) for crumb in app.screen.query(Crumb)]


def trail_of(app: LevaApp) -> tuple[Card, ...]:
    assert app.library is not None
    return app.library.trail()


async def test_enter_on_a_related_command_opens_its_card(
    home: Path, related_present: Related
) -> None:
    case = related_present
    async with make_app(home, StartTarget("query", case.parent)).run_test(size=WIDE) as pilot:
        await press(pilot, "4", *["down"] * case.index, "enter")

        assert current_card(pilot.app).entry.name == case.target
        assert [card.entry.name for card in trail_of(pilot.app)] == [case.parent, case.target]
        assert crumbs_of(pilot.app) == ["search", case.parent, str(case.target)]


async def test_a_related_name_without_an_entry_is_a_hint(
    copied_home: Path, dangling_home: Related
) -> None:
    case = dangling_home
    async with make_app(copied_home, StartTarget("query", case.parent)).run_test(
        size=WIDE
    ) as pilot:
        await press(pilot, "4", *["down"] * case.index, "enter")

        status = status_of(pilot.app)
        assert (status.tone, status.message) == ("hint", f"no entry for {case.name}")
        assert current_card(pilot.app).entry.name == case.parent
        assert len(trail_of(pilot.app)) == 1


async def test_enter_on_a_subcommand_opens_its_card(home: Path, library: Library) -> None:
    card = library.open("git")
    assert card is not None
    sub = card.subcommands[0].name
    async with make_app(home, StartTarget("query", "git")).run_test(size=WIDE) as pilot:
        await press(pilot, "3", "enter")

        assert current_card(pilot.app).breadcrumb == ("git", sub)
        assert crumb_labels(trail_of(pilot.app)) == ["search", "git", f"git {sub}"]
        assert crumbs_of(pilot.app) == ["search", "git", f"git {sub}"]
        assert plain(card_view(pilot.app).border_title) == f"git {sub}"


async def test_history_goes_back_and_forward_and_leaves_at_the_oldest(
    home: Path, related_present: Related
) -> None:
    case = related_present
    async with make_app(home, StartTarget("query", case.parent)).run_test(size=WIDE) as pilot:
        await press(pilot, "4", *["down"] * case.index, "enter")
        assert current_card(pilot.app).entry.name == case.target

        await press(pilot, "backspace")
        assert current_card(pilot.app).entry.name == case.parent
        await press(pilot, "alt+right")
        assert current_card(pilot.app).entry.name == case.target
        await press(pilot, "alt+right")
        assert current_card(pilot.app).entry.name == case.target, "nothing is newer"
        await press(pilot, "alt+left")
        assert current_card(pilot.app).entry.name == case.parent

        await press(pilot, "alt+left")
        assert isinstance(pilot.app.screen, SearchScreen)


async def test_a_click_on_a_crumb_goes_back_to_that_card(
    home: Path, related_present: Related
) -> None:
    case = related_present
    async with make_app(home, StartTarget("query", case.parent)).run_test(size=WIDE) as pilot:
        await press(pilot, "4", *["down"] * case.index, "enter")

        await pilot.click(list(pilot.app.screen.query(Crumb))[1])
        await pilot.pause()
        assert current_card(pilot.app).entry.name == case.parent

        await press(pilot, "alt+right")
        await pilot.click(next(iter(pilot.app.screen.query(Crumb))))
        await pilot.pause()
        assert isinstance(pilot.app.screen, SearchScreen)


# --------------------------------------------------------------------------------------------
# 15. the manual
# --------------------------------------------------------------------------------------------


async def test_the_manual_scrolls_by_line_page_end_and_section(home: Path) -> None:
    async with make_app(home, StartTarget("query", "tar")).run_test(size=WIDE) as pilot:
        await press(pilot, "m")
        view = card_view(pilot.app)
        manual = pilot.app.screen.query_one(ManualView)
        assert view.active_tab == "manual"
        assert manual.loaded
        assert manual.line_count > manual.size.height

        for down, up in (("j", "k"), ("down", "up")):
            await press(pilot, down)
            assert manual.scroll_y == 1
            await press(pilot, up)
            assert manual.scroll_y == 0
        await press(pilot, "pagedown")
        assert 0 < manual.scroll_y <= manual.size.height
        await press(pilot, "pageup")
        assert manual.scroll_y == 0
        for bottom, top in (("G", "g"), ("end", "home")):
            await press(pilot, bottom)
            assert manual.scroll_y == manual.max_scroll_y
            await press(pilot, top)
            assert manual.scroll_y == 0

        headings = manual.headings
        assert len(headings) > 2
        await press(pilot, "right_square_bracket")
        assert manual.scroll_y == headings[1]
        await press(pilot, "right_square_bracket")
        assert manual.scroll_y == headings[2]
        await press(pilot, "left_square_bracket")
        assert manual.scroll_y == headings[1]


async def test_a_wide_manual_page_scrolls_sideways(home: Path) -> None:
    async with make_app(home, StartTarget("query", "tar")).run_test(size=NARROW_COLUMNS) as pilot:
        await press(pilot, "m")
        manual = pilot.app.screen.query_one(ManualView)
        assert manual.max_scroll_x > 0, "the page must be wider than the view"

        await press(pilot, "shift+right")
        assert manual.scroll_x > 0
        await press(pilot, "shift+left")
        assert manual.scroll_x == 0


# --------------------------------------------------------------------------------------------
# 16-18. help, about, focus and quit
# --------------------------------------------------------------------------------------------


async def test_help_filters_scrolls_and_closes(home: Path) -> None:
    async with make_app(home, StartTarget("query", "tar")).run_test(size=(80, 20)) as pilot:
        await press(pilot, "question_mark")
        assert isinstance(pilot.app.screen, HelpScreen)
        keys = pilot.app.screen.query_one("#keys-scroll")
        assert "rebuild the index" in text_of(pilot.app, "#keys-body")
        assert keys.max_scroll_y > 0, "the list must not fit, or this proves nothing"

        for down, up in (("down", "up"), ("pagedown", "pageup")):
            await press(pilot, down)
            assert keys.scroll_y > 0
            await press(pilot, up)
            assert keys.scroll_y == 0

        await type_text(pilot, "copy")
        await pilot.pause()
        body = text_of(pilot.app, "#keys-body")
        assert "copy the selected example" in body
        assert "rebuild" not in body

        await type_text(pilot, "zzz")
        await pilot.pause()
        assert text_of(pilot.app, "#keys-body") == NO_MATCH

        await press(pilot, "escape")
        assert isinstance(pilot.app.screen, CardScreen)


async def test_the_search_box_takes_help_and_about_as_text_until_the_focus_leaves(
    home: Path,
) -> None:
    async with make_app(home).run_test(size=WIDE) as pilot:
        await press(pilot, "question_mark", "a")
        assert isinstance(pilot.app.screen, SearchScreen)
        assert pilot.app.screen.query_text == "?a"

        await press(pilot, "tab", "question_mark")
        assert isinstance(pilot.app.screen, HelpScreen)
        await press(pilot, "question_mark")
        assert isinstance(pilot.app.screen, HelpScreen), "in the filter box `?` is text too"
        await press(pilot, "escape")
        assert isinstance(pilot.app.screen, SearchScreen)


async def test_about_shows_the_version_and_the_index_and_closes(home: Path, picks: Picks) -> None:
    async with make_app(home, StartTarget("query", "tar")).run_test(size=WIDE) as pilot:
        await press(pilot, "a")
        assert isinstance(pilot.app.screen, AboutScreen)
        body = text_of(pilot.app, "#about-body")
        assert VERSION in body
        assert re.search(rf"entries\s+{picks.entries}\b", body)
        for label in ("built", "macos", "content", "curated", "examples", "subcommands"):
            assert label in body

        await press(pilot, "a")
        assert isinstance(pilot.app.screen, CardScreen)
        await press(pilot, "a", "escape")
        assert isinstance(pilot.app.screen, CardScreen)


async def test_slash_returns_to_the_search_box_and_q_is_text_there(home: Path) -> None:
    async with make_app(home, StartTarget("query", "tar")).run_test(size=WIDE) as pilot:
        await press(pilot, "slash")

        assert isinstance(pilot.app.screen, SearchScreen)
        box = pilot.app.screen.query_one("#query", Input)
        assert pilot.app.focused is box

        await press(pilot, "q")
        assert box.value == "q"
        assert pilot.app.return_value is None


async def test_q_outside_the_search_box_quits_with_zero(home: Path) -> None:
    app = make_app(home, StartTarget("query", "tar"))
    async with app.run_test(size=WIDE) as pilot:
        await press(pilot, "q")
    assert app.return_value == 0


async def test_ctrl_c_quits_even_inside_the_search_box(home: Path) -> None:
    app = make_app(home)
    async with app.run_test(size=WIDE) as pilot:
        await type_text(pilot, "ta")
        await press(pilot, "ctrl+c")
    assert app.return_value == 0


# --------------------------------------------------------------------------------------------
# 19. rebuild
# --------------------------------------------------------------------------------------------


@pytest.fixture
def copied_home(home: Path, tmp_path_factory: pytest.TempPathFactory) -> Path:
    """A private copy of the shared index, so a rebuild never touches the session's."""
    target = tmp_path_factory.mktemp("leva-rebuild")
    shutil.copy2(home / "index.db", target / "index.db")
    return target


async def test_one_r_only_hints(copied_home: Path, real_builder: IndexBuilder) -> None:
    async with make_app(copied_home, builder=real_builder).run_test(size=WIDE) as pilot:
        await press(pilot, "tab", "r")

        status = status_of(pilot.app)
        assert (status.tone, status.message) == ("hint", "press r again to rebuild")
        assert isinstance(pilot.app.screen, SearchScreen)


@pytest.mark.timeout(300)
async def test_r_twice_rebuilds_and_returns_to_the_home(
    copied_home: Path, real_builder: IndexBuilder
) -> None:
    async with make_app(copied_home, builder=real_builder).run_test(size=WIDE) as pilot:
        await press(pilot, "tab", "r", "r")
        assert isinstance(pilot.app.screen, IngestScreen)
        assert pilot.app.screen.header.tagline == "Rebuilding your local index"

        await until(pilot, lambda: isinstance(pilot.app.screen, SearchScreen), "the rebuilt home")
        await pilot.pause()

        built = status_of(pilot.app)
        assert built.tone == "success"
        assert pilot.app.library is not None
        count = pilot.app.library.stats().entries
        assert built.message == f"index built: {count} entries"
        assert count > 3000


# --------------------------------------------------------------------------------------------
# 20. entries of every kind
# --------------------------------------------------------------------------------------------

TAGS: Final = {
    "curated": r"",
    "tldr_only": r"",
    "man_only": r"\(man( \w+)?\)",
    "builtin": r"\[(zsh|bash) builtin\]",
    "homebrew": r"\[homebrew\]",
    "other": r"\[other\]",
    "bare": r"",
}


@pytest.mark.parametrize("kind", list(TAGS))
async def test_every_kind_of_entry_opens_by_name_and_by_search_with_its_tag(
    home: Path, picks: Picks, kind: str
) -> None:
    name = need(getattr(picks, kind), kind)
    async with make_app(home, StartTarget("query", name)).run_test(size=WIDE) as pilot:
        card = current_card(pilot.app)
        view = card_view(pilot.app)
        assert plain(view.border_title) == name
        assert plain(view.border_subtitle) == ("[curated]" if card.entry.curated else "")
        wanted = lead_text(card)
        explain = pilot.app.screen.query_one("#explain", Static)
        if wanted is None:
            assert explain.display is False
        else:
            assert explain.display is True
            assert text_of(pilot.app, "#explain") == wanted
        facts = text_of(pilot.app, "#facts")
        assert card.entry.kind.value in facts
        assert card.entry.origin.value in facts

        await press(pilot, "slash")
        await search(pilot, name)
        rows = results_of(pilot.app)
        found = next(i for i, item in enumerate(rows.results) if item.name == name)
        assert re.fullmatch(TAGS[kind], result_tag(rows.results[found]))
        assert re.search(TAGS[kind], str(rows.get_option_at_index(found).prompt))
        rows.highlighted = found
        await press(pilot, "enter")
        assert current_card(pilot.app).entry.id == card.entry.id


async def test_a_bare_executable_says_what_leva_knows(home: Path, picks: Picks) -> None:
    name = need(picks.bare, "bare executable")
    async with make_app(home, StartTarget("query", name)).run_test(size=WIDE) as pilot:
        card = current_card(pilot.app)

        assert text_of(pilot.app, "#explain") == ONLY_INSTALLED
        assert shown_tabs(card) == ["overview"]
        assert "no manual entry" in text_of(pilot.app, "#facts")


async def test_a_manual_only_card_points_to_tab_5(home: Path, picks: Picks) -> None:
    name = need(picks.man_only, "man-only")
    async with make_app(home, StartTarget("query", name)).run_test(size=WIDE) as pilot:
        card = current_card(pilot.app)
        if card.examples or not card.sections:
            pytest.skip("the man-only pick has examples or no manual")

        assert text_of(pilot.app, "#explain") == NOT_EXPLAINED
        await press(pilot, "5")
        assert card_view(pilot.app).active_tab == "manual"


# --------------------------------------------------------------------------------------------
# 21-22. start targets and the size guard
# --------------------------------------------------------------------------------------------


async def test_a_start_name_opens_its_card_over_an_empty_home(home: Path) -> None:
    async with make_app(home, StartTarget("query", "tar")).run_test(size=WIDE) as pilot:
        assert current_card(pilot.app).entry.name == "tar"

        await press(pilot, "escape")

        assert isinstance(pilot.app.screen, SearchScreen)
        assert pilot.app.screen.query_text == ""
        assert pilot.app.screen.query_one("#start").display is True


async def test_start_words_fill_the_search(home: Path) -> None:
    async with make_app(home, StartTarget("query", "compress a folder")).run_test(
        size=WIDE
    ) as pilot:
        await pilot.pause()

        assert isinstance(pilot.app.screen, SearchScreen)
        assert pilot.app.screen.query_text == "compress a folder"
        assert results_of(pilot.app).results


async def test_the_size_guard_shows_and_the_screen_comes_back_unchanged(home: Path) -> None:
    async with make_app(home, StartTarget("query", "tar")).run_test(size=WIDE) as pilot:
        await press(pilot, "2", "down")
        screen = pilot.app.screen
        selected = card_view(pilot.app).selected_example

        await pilot.resize_terminal(50, 20)
        await pilot.pause()
        assert isinstance(pilot.app.screen, NarrowScreen)
        assert text_of(pilot.app, "#size-message") == NARROW_TEXT
        assert NARROW_TEXT == "terminal too narrow (min 60 cols)"

        await pilot.resize_terminal(*WIDE)
        await pilot.pause()
        assert pilot.app.screen is screen
        assert card_view(pilot.app).active_tab == "examples"
        assert card_view(pilot.app).selected_example == selected


# --------------------------------------------------------------------------------------------
# 23-31. every CLI form, in a subprocess
# --------------------------------------------------------------------------------------------

Run = subprocess.CompletedProcess[str]


def run_leva(home: Path, *argv: str) -> Run:
    """Run the installed `leva` without a terminal, over `home` (a temp `LEVA_HOME`)."""
    result = subprocess.run(
        [LEVA, *argv],
        env={**os.environ, "LEVA_HOME": str(home)},
        stdin=subprocess.DEVNULL,
        capture_output=True,
        text=True,
        timeout=CLI_TIMEOUT,
        check=False,
    )
    assert "Traceback" not in result.stdout + result.stderr, result.stderr
    return result


@dataclass(frozen=True)
class BuiltHome:
    """A temp `LEVA_HOME` that `leva --rebuild` filled, and what that run printed."""

    path: Path
    rebuild: Run


@pytest.fixture(scope="session")
def built_home(tmp_path_factory: pytest.TempPathFactory) -> BuiltHome:
    path = tmp_path_factory.mktemp("leva-cli-journeys")
    return BuiltHome(path, run_leva(path, "--rebuild"))


def test_help_and_version_print_and_exit_zero(tmp_path: Path) -> None:
    help_ = run_leva(tmp_path, "--help")
    version = run_leva(tmp_path, "--version")

    assert (help_.returncode, help_.stderr) == (0, "")
    assert help_.stdout.startswith("usage: leva")
    assert "doctor" in help_.stdout
    assert (version.returncode, version.stderr) == (0, "")
    assert re.fullmatch(
        rf"leva {re.escape(leva.__version__)} \(content [0-9a-f]{{12}}\)\n", version.stdout
    )


def test_rebuild_builds_into_an_empty_home_and_prints_only_on_stderr(built_home: BuiltHome) -> None:
    result = built_home.rebuild

    assert result.returncode == 0
    assert result.stdout == ""
    last = result.stderr.splitlines()[-1]
    assert last.startswith(f"built {built_home.path / 'index.db'}: ")
    assert re.search(r"\d+ entries, \d+ curated, \d+ skipped in [\d.]+s$", last)


def test_about_shows_the_facts_of_the_index_and_says_when_there_is_none(
    built_home: BuiltHome, tmp_path: Path
) -> None:
    built = run_leva(built_home.path, "--about")
    empty = run_leva(tmp_path, "--about")

    assert (built.returncode, built.stderr) == (0, "")
    assert leva.__version__ in built.stdout
    assert re.search(r"entries\s+\d+", built.stdout)
    assert (empty.returncode, empty.stderr) == (0, "")
    assert "no index yet" in empty.stdout


def test_doctor_is_all_ok_or_warn_and_offline_needs_no_index(
    built_home: BuiltHome, tmp_path: Path
) -> None:
    online = run_leva(built_home.path, "doctor")
    offline = run_leva(tmp_path, "doctor", "--offline")

    assert (online.returncode, online.stderr) == (0, "")
    lines = online.stdout.splitlines()
    assert lines
    assert all(re.match(r"(ok|warn) \w+: ", line) for line in lines), lines
    assert any(line.startswith("ok index: ") for line in lines)
    assert (offline.returncode, offline.stderr) == (0, "")
    assert len(offline.stdout.splitlines()) == 4
    assert not (tmp_path / "index.db").exists()


@pytest.mark.parametrize("argv", [(), ("tar",), ("compress", "a", "folder")])
def test_the_app_without_a_terminal_exits_2(tmp_path: Path, argv: tuple[str, ...]) -> None:
    result = run_leva(tmp_path, *argv)

    assert (result.returncode, result.stdout) == (2, "")
    assert result.stderr == "leva needs an interactive terminal\n"
    assert not (tmp_path / "index.db").exists()


@pytest.mark.parametrize(
    "argv",
    [
        ("--nope",),
        ("--about", "--version"),
        ("--rebuild", "tar"),
        ("doctor", "--nope"),
        ("doctor", "extra"),
    ],
)
def test_wrong_options_are_a_usage_error(tmp_path: Path, argv: tuple[str, ...]) -> None:
    result = run_leva(tmp_path, *argv)

    assert result.returncode == 2, result.stderr
    assert result.stdout == ""
    assert result.stderr.startswith("usage: leva")
    assert "error: " in result.stderr


def test_a_broken_config_is_an_error_line_not_a_stack_trace(tmp_path: Path) -> None:
    (tmp_path / "config.toml").write_text("sections = [\n")

    rebuild = run_leva(tmp_path, "--rebuild")
    doctor = run_leva(tmp_path, "doctor")

    assert rebuild.returncode == 1
    assert rebuild.stdout == ""
    assert rebuild.stderr.startswith("error: ")
    assert "config" in rebuild.stderr
    assert doctor.returncode == 1
    assert any(line.startswith("fail config: ") for line in doctor.stdout.splitlines())
    assert not (tmp_path / "index.db").exists()


def test_a_damaged_index_is_reported_and_rebuild_repairs_it(tmp_path: Path) -> None:
    index = tmp_path / "index.db"
    index.write_bytes(b"this is not a database " * 400)

    about = run_leva(tmp_path, "--about")
    doctor = run_leva(tmp_path, "doctor")
    assert about.returncode == 1
    assert about.stderr.startswith("error: ")
    assert doctor.returncode == 1
    assert any(line.startswith("fail index: ") for line in doctor.stdout.splitlines())

    rebuild = run_leva(tmp_path, "--rebuild")
    assert rebuild.returncode == 0, rebuild.stderr
    repaired = run_leva(tmp_path, "--about")
    assert (repaired.returncode, repaired.stderr) == (0, "")
    assert re.search(r"entries\s+\d+", repaired.stdout)


def test_an_unwritable_data_folder_is_an_error_line(tmp_path: Path) -> None:
    home = tmp_path / "locked"
    home.mkdir()
    home.chmod(0o500)
    try:
        rebuild = run_leva(home, "--rebuild")
        doctor = run_leva(home, "doctor")
        about = run_leva(home, "--about")
    finally:
        home.chmod(0o700)

    assert rebuild.returncode == 1
    assert rebuild.stderr.startswith("error: ")
    assert doctor.returncode in {0, 1}
    assert doctor.stdout.splitlines(), "doctor must say something"
    assert (about.returncode, about.stderr) == (0, "")
    assert "no index yet" in about.stdout
