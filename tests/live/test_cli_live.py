"""`leva` end to end on this Mac: `main` over the real builder, man pages and a temp `LEVA_HOME`."""

from __future__ import annotations

import io
import logging
import os
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Final

import pytest

import leva
from leva.cli import Runtime, main

MAX_INDEX_BYTES: Final = 100 * 1024 * 1024
MAX_LAUNCH_SECONDS: Final = 2.0
NEEDS_TTY: Final = "leva needs an interactive terminal\n"

_log = logging.getLogger(__name__)


@dataclass(frozen=True)
class Outcome:
    """What one `main` call returned and wrote."""

    code: int
    stdout: str
    stderr: str


@dataclass(frozen=True)
class CliHome:
    """A `LEVA_HOME` holding the index that `leva --rebuild` built, and that build's outcome."""

    path: Path
    rebuild: Outcome
    rebuild_seconds: float


def run_cli(home: Path, *argv: str, interactive: bool = False) -> Outcome:
    """Run `main` against `home` with the real builder and clipboard; the app is never started."""
    stdout, stderr = io.StringIO(), io.StringIO()
    env = {**os.environ, "LEVA_HOME": str(home), "HOME": str(home / "home")}
    runtime = Runtime(
        env=env,
        home=home / "home",
        stdout=stdout,
        stderr=stderr,
        interactive=interactive,
        run_app=lambda app: 0,
    )
    code = main(list(argv), runtime=runtime)
    return Outcome(code, stdout.getvalue(), stderr.getvalue())


@pytest.fixture(scope="session")
def cli_home(tmp_path_factory: pytest.TempPathFactory) -> CliHome:
    """Run `leva --rebuild` once into a temp home and keep the home."""
    home = tmp_path_factory.mktemp("leva-cli-live")
    started = time.perf_counter()
    outcome = run_cli(home, "--rebuild")
    seconds = time.perf_counter() - started
    _log.info(
        "live cli rebuild: %.2fs, index %d bytes: %s",
        seconds,
        (home / "index.db").stat().st_size,
        outcome.stderr.splitlines()[-1:],
    )
    return CliHome(home, outcome, seconds)


def test_rebuild_builds_the_index_headless(cli_home: CliHome) -> None:
    outcome = cli_home.rebuild

    assert outcome.code == 0
    assert outcome.stdout == ""
    assert outcome.stderr.splitlines()[0] == "scan..."
    assert f"built {cli_home.path / 'index.db'}: " in outcome.stderr
    assert 0 < (cli_home.path / "index.db").stat().st_size < MAX_INDEX_BYTES


def test_about_shows_the_index_facts(cli_home: CliHome) -> None:
    outcome = run_cli(cli_home.path, "--about")

    assert outcome.code == 0
    assert leva.__version__ in outcome.stdout
    assert "entries" in outcome.stdout
    assert "no index yet" not in outcome.stdout
    assert outcome.stderr == ""


def test_doctor_reports_everything_ok(cli_home: CliHome) -> None:
    outcome = run_cli(cli_home.path, "doctor")

    lines = outcome.stdout.splitlines()
    _log.info("live doctor:\n%s", outcome.stdout)
    assert outcome.code == 0
    assert [line for line in lines if not line.startswith("ok ")] == []
    assert [line.split(":")[0] for line in lines] == [
        "ok python",
        "ok sqlite",
        "ok content",
        "ok versions",
        "ok config",
        "ok mandoc",
        "ok manpath",
        "ok pbcopy",
        "ok index",
        "ok freshness",
    ]


def test_doctor_offline_needs_no_index(tmp_path: Path) -> None:
    outcome = run_cli(tmp_path, "doctor", "--offline")

    assert outcome.code == 0
    assert len(outcome.stdout.splitlines()) == 4
    assert not (tmp_path / "index.db").exists()


def test_version_and_help_exit_zero(tmp_path: Path) -> None:
    version = run_cli(tmp_path, "--version")
    help_ = run_cli(tmp_path, "--help")

    assert (version.code, help_.code) == (0, 0)
    assert version.stdout.startswith(f"leva {leva.__version__} (content ")
    assert "usage: leva" in help_.stdout


def test_a_query_without_a_terminal_exits_2(tmp_path: Path) -> None:
    outcome = run_cli(tmp_path, "ls")

    assert (outcome.code, outcome.stdout, outcome.stderr) == (2, "", NEEDS_TTY)


def test_an_option_with_a_query_exits_2(tmp_path: Path) -> None:
    outcome = run_cli(tmp_path, "--about", "extra")

    assert outcome.code == 2
    assert outcome.stderr.endswith("leva: error: --about takes no query\n")


@pytest.mark.perf
def test_tui_launch_preparation_is_fast(cli_home: CliHome) -> None:
    started = time.perf_counter()
    outcome = run_cli(cli_home.path, "ls", interactive=True)
    seconds = time.perf_counter() - started

    _log.info("live cli launch preparation (config, manpath, sw_vers, staleness): %.3fs", seconds)
    assert (outcome.code, outcome.stderr) == (0, "")
    assert seconds < MAX_LAUNCH_SECONDS
