"""Live gold set: 50 "I forgot the command" queries against this Mac's index (T-10.18, PRD §7)."""

from __future__ import annotations

import logging
from collections.abc import Iterator
from dataclasses import dataclass
from pathlib import Path
from typing import TYPE_CHECKING, Final

import pytest
import yaml

from leva.repo import Repository
from leva.search import Searcher
from leva.store import open_readonly

if TYPE_CHECKING:
    # pytest loads conftest itself; importing it at runtime would execute it a second time.
    from tests.live.conftest import LiveIndex

QUERIES: Final = Path(__file__).with_name("gold_queries.yaml")
EXPECTED_QUERIES: Final = 50
TOP: Final = 3
MIN_HIT_SHARE: Final = 0.90

_log = logging.getLogger(__name__)


@dataclass(frozen=True, slots=True)
class GoldQuery:
    """One query and the commands that answer it."""

    query: str
    expect: frozenset[str]


def load_gold() -> list[GoldQuery]:
    raw = yaml.safe_load(QUERIES.read_text(encoding="utf-8"))
    return [GoldQuery(item["query"], frozenset(item["expect"])) for item in raw]


@pytest.fixture(scope="module")
def repo(real_index: LiveIndex) -> Iterator[Repository]:
    repository = Repository(open_readonly(real_index.path))
    yield repository
    repository.close()


def test_gold_set_is_well_formed(repo: Repository) -> None:
    gold = load_gold()
    queries = [item.query.casefold() for item in gold]

    assert len(gold) == EXPECTED_QUERIES
    assert len(set(queries)) == EXPECTED_QUERIES, "repeated query"
    unanswerable = [
        item.query
        for item in gold
        if not any(repo.get_entry(name) is not None for name in item.expect)
    ]
    assert not unanswerable, f"no expected command is installed: {unanswerable}"


def test_expected_command_is_in_the_top_three(repo: Repository) -> None:
    searcher = Searcher(repo)
    gold = load_gold()
    misses = []
    for item in gold:
        top = [result.name for result in searcher.search(item.query, limit=TOP)]
        if item.expect.isdisjoint(top):
            misses.append(f"{item.query!r}: got {top}, expected one of {sorted(item.expect)}")

    share = 1 - len(misses) / len(gold)

    _log.info("gold set: %d queries, top-%d share %.2f, misses: %s", len(gold), TOP, share, misses)
    assert share >= MIN_HIT_SHARE, f"top-{TOP} share {share:.2f}; misses: {misses}"
