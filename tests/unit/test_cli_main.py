"""Tests for `main`, `Runtime`, the log file and the console script."""

from __future__ import annotations

import io
import logging
import os
import re
import sys
from collections.abc import Mapping, Sequence
from dataclasses import replace
from importlib import metadata
from logging.handlers import RotatingFileHandler
from pathlib import Path

import pytest

import leva
import leva.cli._wiring as wiring
from leva.cli import Runtime, main, make_builder
from leva.cli._logging import LOG_BACKUPS, LOG_FILE_NAME, MAX_LOG_BYTES, log_to_file
from leva.cli._rebuild import LineProgress
from leva.cli._wiring import Builder
from leva.clipboard import PbcopyClipboard
from leva.config import LevaConfig
from leva.content import content_version, default_root
from leva.ingest import BUSY, IndexBuilder, Staleness
from leva.model import IndexUnavailableError, IngestError
from leva.paths import LevaPaths
from leva.repo import Repository
from leva.sources import SystemInfo
from leva.store import open_readonly
from leva.tui import LevaApp, about_text
from tests.support.cli import FakeIndexBuilder, cli_harness
from tests.support.index_factory import build_fixture_index
from tools import build_index

CONTENT = Path(__file__).resolve().parents[1] / "fixtures" / "content" / "valid"
BUSY_HINT = "wait for it to finish, then try again"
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
        added = [h for h in logger.handlers if h not in before]
        assert [type(h) for h in added] == [logging.NullHandler]

    assert logger.handlers == before


def test_log_to_file_stays_silent_when_the_log_directory_cannot_be_created(
    tmp_path: Path, capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch
) -> None:
    # In the real process the root logger has no handler: a record that finds none is printed,
    # with its traceback, by the stdlib's last-resort handler on stderr. Pytest's own handlers
    # on the root logger would hide that.
    monkeypatch.setattr(logging.getLogger(), "handlers", [])
    blocker = tmp_path / "blocker"
    blocker.write_text("a file, not a directory", encoding="utf-8")

    with log_to_file(blocker):
        try:
            raise ValueError("lost")
        except ValueError:
            logging.getLogger("leva.cli").error("failed", exc_info=True)

    captured = capsys.readouterr()
    assert (captured.out, captured.err) == ("", "")


def test_log_to_file_never_writes_to_stderr_when_the_log_file_cannot_be_opened(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    log_dir = tmp_path / "logs"
    (log_dir / LOG_FILE_NAME).mkdir(parents=True)

    with log_to_file(log_dir) as path:
        logging.getLogger("leva.tui").warning("lost")

    assert path == log_dir / LOG_FILE_NAME
    captured = capsys.readouterr()
    assert (captured.out, captured.err) == ("", "")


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


def test_rebuild_builds_headless_and_reports_on_stderr(tmp_path: Path) -> None:
    h = cli_harness(interactive=False, builder=FakeIndexBuilder(warnings=("probe failed: git",)))

    assert main(["--rebuild"], runtime=h.runtime) == 0

    assert h.builder.build_calls == [tmp_path / "index.db"]
    assert h.stdout.getvalue() == ""
    assert h.stderr.getvalue().splitlines() == [
        "scan...",
        "write (2)...",
        "warning: probe failed: git",
        "skipped x(1): unreadable",
        f"built {tmp_path / 'index.db'}: 2 entries, 1 curated, 1 skipped in 2.5s",
    ]
    assert h.apps == []


def test_rebuild_builds_even_when_the_index_is_fresh() -> None:
    h = cli_harness(builder=FakeIndexBuilder(Staleness.FRESH))

    assert main(["--rebuild"], runtime=h.runtime) == 0

    assert h.builder.staleness_calls == []
    assert len(h.builder.build_calls) == 1


def test_rebuild_with_a_busy_lock_fails_with_the_busy_message(tmp_path: Path) -> None:
    error = IngestError(BUSY, hint=BUSY_HINT)
    h = cli_harness(builder=FakeIndexBuilder(error=error))

    assert main(["--rebuild"], runtime=h.runtime) == 1

    assert h.stderr.getvalue().endswith(
        f"error: another leva is building the index\nhint: {BUSY_HINT}\n"
    )
    log = (tmp_path / "logs" / LOG_FILE_NAME).read_text(encoding="utf-8")
    assert "ERROR leva.cli: another leva is building the index" in log


def test_rebuild_interrupted_returns_130() -> None:
    h = cli_harness(builder=FakeIndexBuilder(error=KeyboardInterrupt()))

    assert main(["--rebuild"], runtime=h.runtime) == 130


def test_rebuild_with_an_invalid_config_never_makes_a_builder(tmp_path: Path) -> None:
    (tmp_path / "config.toml").write_text("sections = [", encoding="utf-8")
    h = cli_harness()

    assert main(["--rebuild"], runtime=h.runtime) == 1

    err = h.stderr.getvalue()
    assert err.startswith("error: config.toml: invalid TOML at line")
    assert "hint: edit" in err
    assert h.configs == []
    assert h.builder.build_calls == []


@pytest.mark.parametrize(("argv", "interactive"), [(["--rebuild"], False), (["ls"], True)])
def test_the_config_and_env_reach_the_builder_factory(
    argv: list[str], interactive: bool, tmp_path: Path
) -> None:
    (tmp_path / "config.toml").write_text('sections = ["1"]\n', encoding="utf-8")
    h = cli_harness(interactive=interactive)
    envs: list[Mapping[str, str]] = []

    def factory(config: LevaConfig, env: Mapping[str, str]) -> Builder:
        envs.append(env)
        return h.runtime.make_builder(config, env)

    runtime = replace(h.runtime, make_builder=factory)

    assert main(argv, runtime=runtime) == 0

    assert h.configs[-1].sections == ("1",)
    assert envs == [runtime.env]


@pytest.mark.parametrize(
    ("state", "needs_build", "system_changed"),
    [
        (Staleness.FRESH, False, False),
        (Staleness.MISSING, True, False),
        (Staleness.VERSION_CHANGED, True, False),
        (Staleness.SYSTEM_CHANGED, False, True),
    ],
)
def test_tui_launch_maps_the_staleness_to_the_app(
    state: Staleness, needs_build: bool, system_changed: bool, tmp_path: Path
) -> None:
    h = cli_harness(interactive=True, builder=FakeIndexBuilder(state))

    assert main(["ls"], runtime=h.runtime) == 0

    (app,) = h.apps
    # no public accessor: the app only acts on these inside `run`, which the harness skips
    assert app._needs_build is needs_build
    assert app._system_changed is system_changed
    assert app._builder is h.builder
    assert h.builder.staleness_calls == [tmp_path / "index.db"]
    assert h.builder.build_calls == []


def test_line_progress_writes_one_line_per_phase_and_warning() -> None:
    stream = io.StringIO()
    progress = LineProgress(stream)

    progress.phase("scan", None)
    progress.phase("render", 0)
    progress.phase("write", 2654)
    progress.advance(5)
    progress.warn("probe failed: git")

    assert stream.getvalue() == (
        "scan...\nrender (0)...\nwrite (2654)...\nwarning: probe failed: git\n"
    )


def test_make_builder_follows_the_config_and_the_injected_discovery(tmp_path: Path) -> None:
    seen: list[tuple[Mapping[str, str], tuple[Path, ...]]] = []

    def man_dirs(env: Mapping[str, str], extra: Sequence[Path]) -> tuple[Path, ...]:
        seen.append((env, tuple(extra)))
        return (tmp_path / "m",)

    env = {"PATH": "/x"}

    def make(config: LevaConfig) -> IndexBuilder:
        return make_builder(
            config,
            env,
            bin_dirs=(tmp_path / "a",),
            man_dirs=man_dirs,
            system=lambda: SystemInfo("26.2", "25C56", "arm64"),
            content_root=CONTENT,
        )

    config = LevaConfig(extra_bin_dirs=(tmp_path / "b",), extra_man_paths=(tmp_path / "m",))
    builder = make(config)

    assert seen == [(env, (tmp_path / "m",))]
    assert make(config).fingerprint() == builder.fingerprint()
    assert make(replace(config, sections=("1",))).fingerprint() != builder.fingerprint()


def test_the_bin_dirs_of_the_home_folder_follow_home() -> None:
    assert [str(path) for path in wiring.user_bin_dirs({"HOME": "/Users/someone"})] == [
        "/Users/someone/.local/bin",
        "/Users/someone/.bun/bin",
        "/Users/someone/.cargo/bin",
    ]


@pytest.mark.parametrize("env", [{}, {"HOME": ""}, {"HOME": "relative"}])
def test_without_an_absolute_home_there_are_no_user_bin_dirs(env: dict[str, str]) -> None:
    assert wiring.user_bin_dirs(env) == ()


def test_make_builder_propagates_a_discovery_failure() -> None:
    def man_dirs(env: Mapping[str, str], extra: Sequence[Path]) -> tuple[Path, ...]:
        raise IngestError("manpath failed")

    with pytest.raises(IngestError, match="manpath failed"):
        make_builder(LevaConfig(), {}, man_dirs=man_dirs, content_root=CONTENT)


def test_default_man_dirs_composes_manpath_and_discovery(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    monkeypatch.setattr(wiring, "run_manpath", lambda env: "/x/man:/y/man")

    dirs = wiring.default_man_dirs({}, (tmp_path / "extra",))

    assert dirs[:2] == (Path("/x/man"), Path("/y/man"))
    assert dirs[-1] == tmp_path / "extra"


def test_now_utc_is_timezone_aware() -> None:
    assert wiring.now_utc().utcoffset() is not None


def test_build_index_tool_delegates_to_the_cli_wiring(monkeypatch: pytest.MonkeyPatch) -> None:
    calls: list[tuple[LevaConfig, Mapping[str, str]]] = []
    sentinel = object()

    def fake_make_builder(config: LevaConfig, env: Mapping[str, str]) -> object:
        calls.append((config, env))
        return sentinel

    monkeypatch.setattr(leva.cli, "make_builder", fake_make_builder)
    env = {"PATH": "/x"}

    assert build_index.make_builder(env) is sentinel
    assert calls == [(LevaConfig(), env)]
