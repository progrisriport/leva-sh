"""Fixtures for the TUI tests: a library over the fixture index."""

from __future__ import annotations

from collections.abc import Iterator
from pathlib import Path

import pytest

from leva.library import Library
from leva.repo import Repository
from leva.search import Searcher
from leva.store import open_readonly


@pytest.fixture
def library(fixture_index: Path) -> Iterator[Library]:
    repo = Repository(open_readonly(fixture_index))
    lib = Library(repo, Searcher(repo))
    yield lib
    lib.close()
