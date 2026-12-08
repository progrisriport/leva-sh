"""Live report: static check of every vendored tldr example (T-7.4, D-017). Never blocks."""

from __future__ import annotations

import logging
import time
from collections import Counter
from collections.abc import Iterator
from typing import TYPE_CHECKING, Final

import pytest

from leva.content import TldrSnapshotProvider, default_root
from leva.repo import Repository
from leva.store import open_readonly
from leva.verify import StaticChecker, tldr_jobs

if TYPE_CHECKING:
    # pytest loads conftest itself; importing it at runtime would execute it a second time.
    from tests.live.conftest import LiveIndex

LISTED: Final = 20

_log = logging.getLogger(__name__)


@pytest.fixture(scope="module")
def repo(real_index: LiveIndex) -> Iterator[Repository]:
    repository = Repository(open_readonly(real_index.path))
    yield repository
    repository.close()


@pytest.mark.timeout(600)
def test_tldr_examples_static_report(repo: Repository) -> None:
    jobs = tldr_jobs(TldrSnapshotProvider(default_root()).load())
    checker = StaticChecker(repo)
    started = time.perf_counter()

    details = [checker.check(spec.cmd) for _, spec in jobs]

    failed = Counter(detail for detail in details if detail is not None)
    total, errors = len(details), sum(failed.values())
    _log.info(
        "tldr static: total=%d passed=%d failed=%d share=%.4f seconds=%.1f",
        total,
        total - errors,
        errors,
        (total - errors) / total if total else 0.0,
        time.perf_counter() - started,
    )
    for detail, count in failed.most_common(LISTED):
        _log.info("tldr static failure x%d: %s", count, detail)
    assert jobs
    assert all(detail is None or isinstance(detail, str) for detail in details)
