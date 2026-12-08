"""Session fixture: build this Mac's real index once for the live ingest checks (T-6.6)."""

from __future__ import annotations

import logging
import os
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Final

import pytest

from leva.ingest import BuildReport, IndexBuilder, NullProgress
from leva.sources import SystemInfo, discover_man_dirs, run_manpath
from tools.build_index import make_builder

LISTED_SKIPS: Final = 20

_log = logging.getLogger(__name__)


@dataclass(frozen=True)
class LiveIndex:
    """The index built from this Mac and how long building it took.

    Attributes:
        path: Location of the index file.
        report: The report of the build.
        wall_seconds: ``time.perf_counter`` around ``build()``.
    """

    path: Path
    report: BuildReport
    wall_seconds: float


@pytest.fixture(scope="session")
def real_builder() -> IndexBuilder:
    """Return a builder over this Mac's man pages, executables and bundled content."""
    builder = make_builder(dict(os.environ))
    man_dirs = discover_man_dirs(run_manpath(dict(os.environ)))
    _log.info("live system: %s; man dirs: %d", SystemInfo.detect(), len(man_dirs))
    return builder


@pytest.fixture(scope="session")
def real_index(real_builder: IndexBuilder, tmp_path_factory: pytest.TempPathFactory) -> LiveIndex:
    """Build this Mac's index once into ``tmp_path_factory.mktemp("leva-live")/index.db``."""
    path = tmp_path_factory.mktemp("leva-live") / "index.db"
    started = time.perf_counter()
    report = real_builder.build(path, NullProgress())
    wall_seconds = time.perf_counter() - started
    _log.info(
        "live build: entries=%d man_pages=%d skipped=%d curated=%d seconds=%.2f wall=%.2f",
        report.entries,
        report.man_pages,
        len(report.skipped),
        report.curated,
        report.seconds,
        wall_seconds,
    )
    for label, reason in report.skipped[:LISTED_SKIPS]:
        _log.info("live build skipped: %s: %s", label, reason)
    return LiveIndex(path=path, report=report, wall_seconds=wall_seconds)
