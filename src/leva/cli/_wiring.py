"""Wire the library, the start target and the Textual app from the runtime."""

from __future__ import annotations

from functools import partial
from pathlib import Path
from typing import TYPE_CHECKING

from leva.library import Library
from leva.paths import LevaPaths
from leva.repo import Repository
from leva.search import Searcher
from leva.store import open_readonly
from leva.tui import LevaApp, StartTarget

if TYPE_CHECKING:
    from leva.cli._runtime import Runtime


def open_library(index_db: Path) -> Library:
    """Open the index read-only and return the library over it.

    Raises:
        IndexUnavailableError: The index is missing, unreadable or has another schema version.
    """
    repo = Repository(open_readonly(index_db))
    return Library(repo, Searcher(repo))


def start_target(query: str) -> StartTarget:
    """Return where the app starts: the search home for a blank query, else the query."""
    text = " ".join(query.split())
    return StartTarget("query", text) if text else StartTarget("search", "")


def create_app(start: StartTarget, paths: LevaPaths, runtime: Runtime) -> LevaApp:
    """Create the app over the index in `paths`, copying through `runtime.clipboard`."""
    return LevaApp(
        partial(open_library, paths.index_db),
        runtime.clipboard,
        None,
        start,
        paths,
        needs_build=False,
    )
