"""Integration tests for `leva doctor`: the checks, their text and the exit status."""

from __future__ import annotations

import sqlite3
from collections.abc import Mapping, Sequence
from dataclasses import replace
from pathlib import Path

import pytest

import leva
from leva.cli import main
from leva.cli._doctor import Check, collect_checks, format_check, run_doctor
from leva.config import LevaConfig
from leva.ingest import Staleness
from leva.model import IngestError
from leva.paths import LevaPaths
from leva.repo import Repository
from leva.store import open_readonly
from tests.support.cli import CliHarness, FakeIndexBuilder, cli_harness
from tests.support.fake_bin import fake_bin
from tests.support.index_factory import build_fixture_index

VALID_CONTENT = Path(__file__).resolve().parent.parent / "fixtures" / "content" / "valid"


def _paths(harness: CliHarness) -> LevaPaths:
    return LevaPaths.resolve(harness.runtime.env, harness.runtime.home)


def _by_name(checks: list[Check]) -> dict[str, Check]:
    return {check.name: check for check in checks}


def _online(
    harness: CliHarness,
    tmp_path: Path,
    *,
    mandoc: Path | None = None,
    pbcopy: Path | None = None,
    man_dir: Path | None = None,
) -> dict[str, Check]:
    """Run the online checks with every system lookup pointed inside `tmp_path`."""
    bins = tmp_path / "bin"
    man = tmp_path / "man" if man_dir is None else man_dir
    checks = collect_checks(
        _paths(harness),
        harness.runtime,
        offline=False,
        mandoc=fake_bin(bins, "mandoc", "exit 0") if mandoc is None else mandoc,
        pbcopy=fake_bin(bins, "pbcopy", "exit 0") if pbcopy is None else pbcopy,
        man_dirs=lambda _env, _extra: (man,),
    )
    return _by_name(checks)


def test_doctor_offline_prints_four_ok_lines_without_a_builder() -> None:
    harness = cli_harness(interactive=False)

    code = main(["doctor", "--offline"], runtime=harness.runtime)

    lines = harness.stdout.getvalue().splitlines()
    assert code == 0
    assert [line.split(":")[0] for line in lines] == [
        "ok python",
        "ok sqlite",
        "ok content",
        "ok versions",
    ]
    assert harness.configs == []
    assert harness.stderr.getvalue() == ""


def test_format_check_appends_the_hint_in_parentheses() -> None:
    assert format_check(Check("fail", "x", "d", "h")) == "fail x: d (h)"
    assert format_check(Check("ok", "x", "d")) == "ok x: d"


def test_python_check_fails_below_the_minimum() -> None:
    harness = cli_harness()

    old = collect_checks(_paths(harness), harness.runtime, offline=True, python=(3, 10, 4))
    new = collect_checks(_paths(harness), harness.runtime, offline=True, python=(3, 11, 0))

    assert old[0] == Check(
        "fail", "python", "3.10.4 is older than 3.11", "install python 3.11 or newer"
    )
    assert new[0] == Check("ok", "python", "3.11.0")


def test_sqlite_check_names_a_missing_fts5() -> None:
    harness = cli_harness()

    def no_fts5(_database: str) -> sqlite3.Connection:
        raise sqlite3.OperationalError("no such module: fts5")

    broken = collect_checks(_paths(harness), harness.runtime, offline=True, connect=no_fts5)
    real = collect_checks(_paths(harness), harness.runtime, offline=True)

    assert broken[1].status == "fail"
    assert broken[1].detail.endswith(", no fts5")
    assert broken[1].hint == "use a python whose sqlite has fts5"
    assert real[1].status == "ok"
    assert real[1].detail == f"{sqlite3.sqlite_version}, fts5"


def test_content_check_reports_an_invalid_curated_file(tmp_path: Path) -> None:
    harness = cli_harness()
    commands = tmp_path / "commands"
    commands.mkdir()
    (commands / "bad.yaml").write_text("schema: 2\n", encoding="utf-8")

    checks = collect_checks(_paths(harness), harness.runtime, offline=True, content_root=tmp_path)

    content = _by_name(checks)["content"]
    assert content.status == "fail"
    assert content.detail.startswith("commands/bad.yaml")


def test_content_check_counts_curated_commands_and_tldr_pages() -> None:
    harness = cli_harness()

    checks = collect_checks(
        _paths(harness), harness.runtime, offline=True, content_root=VALID_CONTENT
    )

    assert _by_name(checks)["content"] == Check("ok", "content", "2 curated commands, 0 tldr pages")


def test_versions_check_names_the_leva_version() -> None:
    harness = cli_harness()

    versions = _by_name(collect_checks(_paths(harness), harness.runtime, offline=True))["versions"]

    assert versions.status == "ok"
    assert versions.detail.startswith(f"leva {leva.__version__}, content ")


def test_binaries_present_are_ok_and_absent_ones_differ_in_severity(tmp_path: Path) -> None:
    harness = cli_harness()
    missing = tmp_path / "missing"

    present = _online(harness, tmp_path)
    absent = _online(harness, tmp_path, mandoc=missing / "mandoc", pbcopy=missing / "pbcopy")

    assert present["mandoc"].status == "ok"
    assert present["pbcopy"].status == "ok"
    assert absent["mandoc"] == Check(
        "fail",
        "mandoc",
        f"not found: {missing / 'mandoc'}",
        "man pages cannot be read without it",
    )
    assert absent["pbcopy"] == Check(
        "warn", "pbcopy", f"not found: {missing / 'pbcopy'}", "copying examples will not work"
    )


def test_a_file_without_the_execute_bit_is_not_found(tmp_path: Path) -> None:
    harness = cli_harness()
    plain = tmp_path / "mandoc"
    plain.write_text("x", encoding="utf-8")
    plain.chmod(0o644)

    checks = _online(harness, tmp_path, mandoc=plain)

    assert checks["mandoc"].status == "fail"


def test_manpath_check_counts_present_directories(tmp_path: Path) -> None:
    harness = cli_harness()
    (tmp_path / "man").mkdir()

    present = _online(harness, tmp_path)
    absent = _online(harness, tmp_path, man_dir=tmp_path / "nowhere")

    assert present["manpath"] == Check("ok", "manpath", "1 man dirs, 1 present")
    assert absent["manpath"] == Check("fail", "manpath", "no man directory found", "check MANPATH")


def test_manpath_check_reports_an_ingest_error(tmp_path: Path) -> None:
    harness = cli_harness()

    def broken(_env: Mapping[str, str], _extra: Sequence[Path]) -> tuple[Path, ...]:
        raise IngestError("cannot run manpath", hint="is man installed?")

    checks = _by_name(
        collect_checks(
            _paths(harness),
            harness.runtime,
            offline=False,
            mandoc=fake_bin(tmp_path, "mandoc", "exit 0"),
            pbcopy=fake_bin(tmp_path, "pbcopy", "exit 0"),
            man_dirs=broken,
        )
    )

    assert checks["manpath"] == Check("fail", "manpath", "cannot run manpath", "is man installed?")


def test_missing_index_warns_and_skips_freshness(tmp_path: Path) -> None:
    harness = cli_harness()

    checks = _online(harness, tmp_path)

    index_db = _paths(harness).index_db
    assert checks["index"] == Check(
        "warn", "index", f"index missing: {index_db}", "run leva or leva --rebuild"
    )
    assert "freshness" not in checks
    assert harness.builder.staleness_calls == []


def test_run_doctor_returns_zero_for_warn_only_output(monkeypatch: pytest.MonkeyPatch) -> None:
    harness = cli_harness()
    warn_only = [Check("ok", "a", "1"), Check("warn", "b", "2", "h")]
    monkeypatch.setattr("leva.cli._doctor.collect_checks", lambda *_a, **_k: warn_only)

    code = run_doctor(_paths(harness), harness.runtime, offline=False)

    assert code == 0
    assert harness.stdout.getvalue() == "ok a: 1\nwarn b: 2 (h)\n"


def test_run_doctor_returns_one_for_a_failed_check(monkeypatch: pytest.MonkeyPatch) -> None:
    harness = cli_harness()
    monkeypatch.setattr(
        "leva.cli._doctor.collect_checks", lambda *_a, **_k: [Check("fail", "a", "1")]
    )

    assert run_doctor(_paths(harness), harness.runtime, offline=True) == 1
    assert harness.stdout.getvalue() == "fail a: 1\n"


@pytest.mark.parametrize(
    ("state", "status", "detail"),
    [
        (Staleness.FRESH, "ok", "up to date"),
        (Staleness.SYSTEM_CHANGED, "warn", "the system changed since the build"),
        (Staleness.VERSION_CHANGED, "warn", "built by another leva or content version"),
        (Staleness.MISSING, "fail", "index unreadable"),
    ],
)
def test_freshness_maps_the_staleness(
    tmp_path: Path, state: Staleness, status: str, detail: str
) -> None:
    harness = cli_harness(builder=FakeIndexBuilder(state))
    build_fixture_index(_paths(harness).index_db)

    checks = _online(harness, tmp_path)

    assert checks["freshness"].status == status
    assert checks["freshness"].detail == detail
    assert harness.builder.staleness_calls == [_paths(harness).index_db]


def test_index_check_reports_the_counts_and_the_build_time(tmp_path: Path) -> None:
    harness = cli_harness(builder=FakeIndexBuilder(Staleness.FRESH))
    build_fixture_index(_paths(harness).index_db)

    repo = Repository(open_readonly(_paths(harness).index_db))
    try:
        stats = repo.stats()
    finally:
        repo.close()

    checks = _online(harness, tmp_path)

    assert checks["index"].status == "ok"
    assert checks["index"].detail.startswith(
        f"{stats.entries} entries, {stats.curated} curated, built 2026-01-01"
    )


def test_freshness_reports_a_builder_factory_failure(tmp_path: Path) -> None:
    harness = cli_harness()
    build_fixture_index(_paths(harness).index_db)

    def broken(_config: LevaConfig, _env: Mapping[str, str]) -> FakeIndexBuilder:
        raise IngestError("cannot read macOS version: sw_vers failed", hint="run on macOS")

    runtime = replace(harness.runtime, make_builder=broken)
    checks = _by_name(
        collect_checks(
            _paths(harness),
            runtime,
            offline=False,
            mandoc=fake_bin(tmp_path, "mandoc", "exit 0"),
            pbcopy=fake_bin(tmp_path, "pbcopy", "exit 0"),
            man_dirs=lambda _env, _extra: (tmp_path,),
        )
    )

    assert checks["freshness"] == Check(
        "fail",
        "freshness",
        "cannot check: cannot read macOS version: sw_vers failed",
        "run on macOS",
    )


def test_a_garbage_index_fails_and_makes_the_doctor_exit_one(tmp_path: Path) -> None:
    harness = cli_harness()
    index_db = _paths(harness).index_db
    index_db.parent.mkdir(parents=True, exist_ok=True)
    index_db.write_bytes(b"this is not a database" * 100)

    checks = _online(harness, tmp_path)
    code = main(["doctor"], runtime=harness.runtime)

    assert checks["index"] == Check(
        "fail", "index", f"index unreadable: {index_db}", "run leva --rebuild"
    )
    assert "freshness" not in checks
    assert code == 1


def test_an_invalid_config_fails_but_the_other_checks_still_run(tmp_path: Path) -> None:
    harness = cli_harness()
    config_file = _paths(harness).config_file
    config_file.parent.mkdir(parents=True, exist_ok=True)
    config_file.write_text("sections = [\n", encoding="utf-8")

    checks = _online(harness, tmp_path)

    assert checks["config"].status == "fail"
    assert checks["config"].detail.startswith("config.toml: invalid TOML at line ")
    assert checks["config"].hint is not None
    assert {"mandoc", "manpath", "pbcopy", "index"} <= checks.keys()


def test_config_check_names_the_file_or_the_defaults(tmp_path: Path) -> None:
    harness = cli_harness()
    config_file = _paths(harness).config_file

    defaults = _online(harness, tmp_path)["config"]
    config_file.parent.mkdir(parents=True, exist_ok=True)
    config_file.write_text('sections = ["1"]\n', encoding="utf-8")
    present = _online(harness, tmp_path)["config"]

    assert defaults == Check("ok", "config", f"defaults (no {config_file})")
    assert present == Check("ok", "config", str(config_file))


def test_doctor_needs_no_terminal_and_keeps_stderr_clean() -> None:
    harness = cli_harness(interactive=False)

    main(["doctor"], runtime=harness.runtime)

    names = [line.split(":")[0].split(" ")[1] for line in harness.stdout.getvalue().splitlines()]
    assert names == [
        "python",
        "sqlite",
        "content",
        "versions",
        "config",
        "mandoc",
        "manpath",
        "pbcopy",
        "index",
    ]
    assert harness.stderr.getvalue() == ""
    assert harness.apps == []
