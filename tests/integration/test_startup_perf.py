"""Startup budget (T-11.1, NFR-1): from the spawn of `leva` to its header in a terminal."""

from __future__ import annotations

import os
import platform
import statistics
import sys
from pathlib import Path
from typing import Final

import pytest

from leva.store import open_readonly
from tests.support.index_factory import FixtureData, build_fixture_index, load_fixture
from tools.bench_startup import BUDGET_SECONDS, StartupError, main, measure, time_to_header
from tools.build_index import make_builder

ATTEMPTS: Final = 3

apple_silicon = pytest.mark.skipif(
    sys.platform != "darwin" or platform.machine() != "arm64" or "CI" in os.environ,
    reason="NFR-1 is a budget for an Apple Silicon Mac, not for a shared CI machine",
)


@pytest.fixture
def fresh_home(tmp_path: Path) -> Path:
    """A `LEVA_HOME` whose fixture index has the fingerprint of this Mac, so nothing is built."""
    data = load_fixture()
    meta = {**data.meta, **make_builder(dict(os.environ)).fingerprint().meta()}
    build_fixture_index(tmp_path / "index.db", FixtureData(meta, data.entries))
    return tmp_path


@pytest.mark.perf
@apple_silicon
def test_header_appears_within_the_budget(fresh_home: Path) -> None:
    before = (fresh_home / "index.db").read_bytes()
    medians: list[float] = []
    # Other work on the machine only makes a start slower: the best of a few medians counts.
    for _ in range(ATTEMPTS):
        medians.append(statistics.median(measure(fresh_home, dict(os.environ))))
        if medians[-1] <= BUDGET_SECONDS:
            break

    assert min(medians) <= BUDGET_SECONDS, f"medians: {[round(m * 1000) for m in medians]} ms"
    assert (fresh_home / "index.db").read_bytes() == before, "the index was rebuilt"
    open_readonly(fresh_home / "index.db").close()


def test_time_to_header_waits_for_a_marker_split_over_writes() -> None:
    script = "printf 'less eff'; sleep 0.2; printf 'ort, more thought'; sleep 30"
    seconds = time_to_header(["/bin/sh", "-c", script], {"PATH": "/usr/bin:/bin"})
    assert 0.2 <= seconds < 5


def test_time_to_header_reports_a_command_that_ends_first() -> None:
    with pytest.raises(StartupError, match=r"ended before the header; last output: .*no index"):
        time_to_header(["/bin/sh", "-c", "echo no index"], {"PATH": "/usr/bin:/bin"})


def test_time_to_header_gives_up_at_the_timeout() -> None:
    with pytest.raises(StartupError, match="no header in time"):
        time_to_header(["/bin/sh", "-c", "sleep 30"], {"PATH": "/usr/bin:/bin"}, timeout=0.2)


@pytest.mark.parametrize(("seconds", "status"), [(0.300, 0), (0.301, 1)])
def test_main_reports_the_median_against_the_budget(
    seconds: float,
    status: int,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    monkeypatch.setattr(
        "tools.bench_startup.measure", lambda home, env, runs: [0.1, seconds, 0.9][:runs]
    )
    assert main(["--home", str(tmp_path), "--runs", "3"]) == status
    assert f"over 3 runs: median {seconds * 1000:.0f} ms, min 100 ms" in capsys.readouterr().out
