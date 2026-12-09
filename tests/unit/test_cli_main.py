"""Tests for `main`, `Runtime`, the log file and the console script."""

from __future__ import annotations

import logging
import os
import re
import sys
from importlib import metadata
from logging.handlers import RotatingFileHandler
from pathlib import Path

import pytest

import leva
from leva.cli import Runtime, main
from leva.cli._logging import LOG_BACKUPS, LOG_FILE_NAME, MAX_LOG_BYTES, log_to_file
from leva.clipboard import PbcopyClipboard
from leva.content import content_version, default_root
from leva.model import IndexUnavailableError
from leva.paths import LevaPaths
from leva.repo import Repository
from leva.store import open_readonly
from leva.tui import LevaApp, about_text
from tests.support.cli import cli_harness
from tests.support.index_factory import build_fixture_index

NEEDS_TTY = "leva needs an interactive terminal\n"


def test_version_prints_the_leva_and_content_versions() -> None:
    h = cli_harness(interactive=False)

    assert main(["--version"], runtime=h.runtime) == 0

    expected = f"leva {leva.__version__} (content {content_version(default_root())[:12]})\n"
    assert h.stdout.getvalue() == expected
    assert h.stderr.getvalue() == ""


def test_about_without_an_index_says_so(tmp_path: Path) -> None:
    h = cli_harness()

    assert main(["--about"], runtime=h.runtime) == 0

    out = h.stdout.getvalue()
    for text in ("no index yet", "MIT (LICENSE)", "CC BY 4.0 (LICENSE-CONTENT)", leva.__version__):
        assert text in out
    assert "attribution" not in out
    assert h.stderr.getvalue() == ""


def test_about_with_an_index_shows_its_facts(tmp_path: Path) -> None:
    build_fixture_index(tmp_path / "index.db")
    h = cli_harness()

    assert main(["--about"], runtime=h.runtime) == 0

    repo = Repository(open_readonly(tmp_path / "index.db"))
    try:
        expected = about_text(leva.__version__, repo.meta(), repo.stats()).plain
        entries = repo.stats().entries
    finally:
        repo.close()
    out = h.stdout.getvalue()
    assert out == expected + "\n"
    assert "2026-01-01" in out
    assert re.search(rf"entries\s+{entries}\b", out)


def test_about_with_a_garbage_index_fails_with_a_hint(tmp_path: Path) -> None:
    (tmp_path / "index.db").write_bytes(b"this is not a database" * 100)
    h = cli_harness()

    assert main(["--about"], runtime=h.runtime) == 1

    err = h.stderr.getvalue()
    assert err.startswith("error: index unreadable:")
    assert "hint: run leva --rebuild" in err
    assert h.stdout.getvalue() == ""
    log = (tmp_path / "logs" / LOG_FILE_NAME).read_text(encoding="utf-8")
    assert "ERROR leva.cli: index unreadable:" in log
    assert "(hint: run leva --rebuild)" in log
    assert "sqlite3.DatabaseError" in log
    assert "Traceback" not in err


@pytest.mark.parametrize("argv", [[], ["ls"]])
def test_tui_launch_needs_a_terminal(argv: list[str], tmp_path: Path) -> None:
    h = cli_harness(interactive=False)

    assert main(argv, runtime=h.runtime) == 2

    assert h.stderr.getvalue() == NEEDS_TTY
    assert h.stdout.getvalue() == ""
    assert h.apps == []
    assert not (tmp_path / "logs").exists()


@pytest.mark.parametrize(("exit_code", "status"), [(0, 0), (None, 0), (3, 3)])
def test_tui_launch_runs_the_app_and_returns_its_code(
    exit_code: int | None, status: int, tmp_path: Path
) -> None:
    h = cli_harness(interactive=True, exit_code=exit_code)

    assert main(["ls"], runtime=h.runtime) == status

    (app,) = h.apps
    assert isinstance(app, LevaApp)
    assert app.paths == LevaPaths.resolve(h.runtime.env, h.runtime.home)
    assert h.stdout.getvalue() == ""


def test_interrupt_returns_130_silently() -> None:
    h = cli_harness(interactive=True, raise_in_app=KeyboardInterrupt())

    assert main([], runtime=h.runtime) == 130

    assert h.stderr.getvalue() == ""


def test_a_leva_error_prints_message_and_hint_and_is_logged(tmp_path: Path) -> None:
    error = IndexUnavailableError("boom", hint="run leva --rebuild")
    h = cli_harness(interactive=True, raise_in_app=error)

    assert main([], runtime=h.runtime) == 1

    assert h.stderr.getvalue() == "error: boom\nhint: run leva --rebuild\n"
    assert "boom" in (tmp_path / "logs" / LOG_FILE_NAME).read_text(encoding="utf-8")


def test_a_leva_error_without_a_hint_prints_one_line(tmp_path: Path) -> None:
    h = cli_harness(interactive=True, raise_in_app=IndexUnavailableError("boom"))

    assert main([], runtime=h.runtime) == 1

    assert h.stderr.getvalue() == "error: boom\n"
    log = (tmp_path / "logs" / LOG_FILE_NAME).read_text(encoding="utf-8")
    assert "ERROR leva.cli: boom\n" in log
    assert "hint" not in log


def test_relative_leva_home_is_an_error() -> None:
    h = cli_harness(env={**os.environ, "LEVA_HOME": "rel/dir"})

    assert main(["--about"], runtime=h.runtime) == 1

    assert h.stderr.getvalue() == (
        "error: LEVA_HOME: not an absolute path: 'rel/dir'\n"
        "hint: set LEVA_HOME to an absolute directory, or unset it\n"
    )


def test_usage_errors_and_help_go_through_main() -> None:
    h = cli_harness()

    assert main(["--version", "ls"], runtime=h.runtime) == 2
    assert h.stderr.getvalue().endswith("leva: error: --version takes no query\n")

    h = cli_harness()
    assert main(["--help"], runtime=h.runtime) == 0
    assert "usage: leva" in h.stdout.getvalue()


def test_main_reads_sys_argv_without_argv(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(sys, "argv", ["leva", "--version"])
    h = cli_harness()

    assert main(runtime=h.runtime) == 0

    assert h.stdout.getvalue().startswith(f"leva {leva.__version__} (content ")


def test_log_records_reach_the_file_and_the_logger_is_restored(tmp_path: Path) -> None:
    logger = logging.getLogger("leva")
    before = (list(logger.handlers), logger.level, logger.propagate)
    h = cli_harness(interactive=True)

    def run_app(app: LevaApp) -> int | None:
        logging.getLogger("leva.tui").warning("hello")
        return 0

    runtime = Runtime(
        env=h.runtime.env,
        home=h.runtime.home,
        stdout=h.stdout,
        stderr=h.stderr,
        interactive=True,
        run_app=run_app,
    )

    assert main([], runtime=runtime) == 0

    log = (tmp_path / "logs" / LOG_FILE_NAME).read_text(encoding="utf-8")
    assert "WARNING leva.tui: hello" in log
    assert (h.stdout.getvalue(), h.stderr.getvalue()) == ("", "")
    assert (list(logger.handlers), logger.level, logger.propagate) == before


def test_log_to_file_attaches_and_closes_a_rotating_handler(tmp_path: Path) -> None:
    logger = logging.getLogger("leva")
    before = list(logger.handlers)

    with log_to_file(tmp_path / "logs") as path:
        added = [h for h in logger.handlers if h not in before]
        assert path == tmp_path / "logs" / LOG_FILE_NAME
        assert len(added) == 1
        handler = added[0]
        assert isinstance(handler, RotatingFileHandler)
        assert (handler.maxBytes, handler.backupCount) == (MAX_LOG_BYTES, LOG_BACKUPS)
        assert (MAX_LOG_BYTES, LOG_BACKUPS) == (1_048_576, 3)
        assert logger.level == logging.DEBUG
        assert logger.propagate is False
        logger.info("inside")

    assert logger.handlers == before
    assert handler.stream is None
    assert "inside" in path.read_text(encoding="utf-8")


def test_log_to_file_removes_the_handler_when_the_block_raises(tmp_path: Path) -> None:
    logger = logging.getLogger("leva")
    before = list(logger.handlers)

    with pytest.raises(RuntimeError, match="bang"), log_to_file(tmp_path / "logs"):
        raise RuntimeError("bang")

    assert logger.handlers == before


def test_log_to_file_without_a_writable_directory_yields_none(tmp_path: Path) -> None:
    blocker = tmp_path / "blocker"
    blocker.write_text("a file, not a directory", encoding="utf-8")
    logger = logging.getLogger("leva")
    before = list(logger.handlers)

    with log_to_file(blocker) as path:
        assert path is None
        assert logger.handlers == before


def test_about_still_works_when_the_log_directory_is_unusable(tmp_path: Path) -> None:
    (tmp_path / "logs").write_text("a file, not a directory", encoding="utf-8")
    h = cli_harness()

    assert main(["--about"], runtime=h.runtime) == 0

    assert "no index yet" in h.stdout.getvalue()


def test_runtime_from_process_reads_the_process(tmp_path: Path) -> None:
    runtime = Runtime.from_process()

    assert runtime.env["LEVA_HOME"] == str(tmp_path)
    assert runtime.home == Path(os.environ["HOME"])
    assert runtime.stdout is sys.stdout
    assert runtime.stderr is sys.stderr
    assert isinstance(runtime.interactive, bool)
    assert isinstance(runtime.clipboard, PbcopyClipboard)


def test_the_console_script_points_at_main() -> None:
    scripts = {ep.name: ep.value for ep in metadata.entry_points(group="console_scripts")}

    assert scripts["leva"] == "leva.cli:main"
