"""`leva <query>` through `main`: the wired app opens the card or the search home."""

from __future__ import annotations

from collections.abc import Callable
from pathlib import Path

from textual.pilot import Pilot

from leva.cli import main
from leva.ingest import Staleness
from leva.tui import LevaApp
from leva.tui.screens import CardScreen, SearchScreen
from tests.support.cli import FakeIndexBuilder, cli_harness
from tests.support.index_factory import build_fixture_index
from tests.support.tui import MEDIUM

POLLS = 50


def launch(tmp_path: Path, query: str) -> LevaApp:
    """Run `main` over the fixture index with a fresh fake builder; return the recorded app."""
    build_fixture_index(tmp_path / "index.db")
    h = cli_harness(interactive=True, builder=FakeIndexBuilder(Staleness.FRESH))

    assert main([query], runtime=h.runtime) == 0

    (app,) = h.apps
    return app


async def settle(pilot: Pilot[int], ready: Callable[[], bool]) -> None:
    """Let the app process messages until `ready()` holds, for a bounded number of pauses."""
    for _ in range(POLLS):
        await pilot.pause()
        if ready():
            return


async def test_leva_ls_opens_the_ls_card(tmp_path: Path) -> None:
    app = launch(tmp_path, "ls")

    async with app.run_test(size=MEDIUM) as pilot:

        def on_ls_card() -> bool:
            return isinstance(app.screen, CardScreen) and app.screen.card.entry.name == "ls"

        await settle(pilot, on_ls_card)
        assert on_ls_card()


async def test_an_unknown_query_prefills_the_search_home(tmp_path: Path) -> None:
    app = launch(tmp_path, "no-such-command-xyz")

    async with app.run_test(size=MEDIUM) as pilot:

        def on_home() -> bool:
            return (
                isinstance(app.screen, SearchScreen)
                and app.screen.query_text == "no-such-command-xyz"
            )

        await settle(pilot, on_home)
        assert on_home()
