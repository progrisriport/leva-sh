"""Tests for `python -m leva.verify`: job selection, statistics, output and exit codes (T-7.4)."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from leva.content import CuratedCommand, CuratedYamlProvider, TldrPage, TldrSnapshotProvider
from leva.model import Kind, Origin, Section
from leva.store import NewEntry
from leva.verify import (
    ModeStats,
    VerifyResult,
    curated_jobs,
    format_result,
    format_stats,
    format_summary,
    mode_stats,
    tldr_jobs,
)
from leva.verify.__main__ import main
from tests.support.index_factory import FixtureData, FixtureEntry, build_fixture_index

ALPHA = """\
schema: 1
kind: command
name: alpha
summary: A synthetic command.
explain: Used by the verify CLI tests.
intents:
  - do something
examples:
  - id: alpha-exec
    desc: Print a word
    cmd: echo hello
    verify:
      mode: exec
      setup: touch seed
      stdout_contains:
        - hello
  - id: alpha-static
    desc: List files
    cmd: ls -l
    verify:
      mode: static
  - id: alpha-skip
    desc: Not run
    cmd: ls -h
    verify:
      mode: skip
      reason: needs a real disk
"""

BETA = """\
schema: 1
kind: command
name: beta
summary: Another synthetic command.
explain: Used by the verify CLI tests.
intents:
  - do something else
examples:
  - id: beta-static
    desc: List files
    cmd: ls -h
    verify:
      mode: static
      min_macos: "99"
"""


def command_text(name: str, cmd: str, verify: str, *, example_id: str | None = None) -> str:
    return (
        "schema: 1\nkind: command\n"
        f"name: {name}\nsummary: A synthetic command.\nexplain: Used by the tests.\n"
        "intents:\n  - do something\nexamples:\n"
        f"  - id: {example_id or f'{name}-run'}\n    desc: Run it\n    cmd: {cmd}\n"
        f"    verify:\n{verify}"
    )


def write_command(root: Path, name: str, text: str) -> None:
    path = root / "commands" / f"{name}.yaml"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def write_tldr(root: Path, *pages: tuple[str, tuple[str, ...]]) -> None:
    path = root / "tldr" / "common.jsonl"
    path.parent.mkdir(parents=True, exist_ok=True)
    lines = [
        json.dumps(
            {
                "name": name,
                "platform": "common",
                "description": f"{name} page",
                "examples": [{"desc": "Example", "cmd": cmd} for cmd in cmds],
            }
        )
        for name, cmds in pages
    ]
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")


@pytest.fixture
def root(tmp_path: Path) -> Path:
    content = tmp_path / "content"
    write_command(content, "alpha", ALPHA)
    write_command(content, "beta", BETA)
    return content


@pytest.fixture
def index(tmp_path: Path) -> Path:
    new = NewEntry(
        name="ls",
        section="1",
        kind=Kind.EXECUTABLE,
        origin=Origin.MACOS,
        summary="list files",
        path="/bin/ls",
        has_man=True,
        curated=False,
        rank=0,
    )
    item = FixtureEntry(new, sections=(Section("OPTIONS", "-l -h --color", 0),))
    return build_fixture_index(tmp_path / "index.db", FixtureData(meta={}, entries=(item,)))


def run(
    capsys: pytest.CaptureFixture[str], root: Path, *args: str
) -> tuple[int, list[str], list[str]]:
    code = main(list(args), content_root=root)
    captured = capsys.readouterr()
    return code, captured.out.splitlines(), captured.err.splitlines()


def test_every_example_passes(capsys: pytest.CaptureFixture[str], root: Path, index: Path) -> None:
    code, out, err = run(capsys, root, "--index", str(index), "--min-macos", "10")

    assert code == 0
    assert err == []
    assert out == [
        "pass alpha-exec: ok",
        "pass alpha-static: ok",
        "skip alpha-skip: needs a real disk",
        "skip beta-static: needs macOS 99",
        "4 examples: 2 passed, 0 failed, 2 skipped",
    ]


def test_a_failing_exec_example_gives_exit_1(
    capsys: pytest.CaptureFixture[str], root: Path, index: Path
) -> None:
    write_command(
        root,
        "gamma",
        command_text(
            "gamma", "echo hello", "      mode: exec\n      stdout_contains:\n        - bye\n"
        ),
    )

    code, out, _ = run(capsys, root, "--index", str(index), "--command", "gamma")

    assert code == 1
    assert out == [
        "fail gamma-run: stdout lacks 'bye'",
        "1 examples: 0 passed, 1 failed, 0 skipped",
    ]


def test_command_selects_one_command(
    capsys: pytest.CaptureFixture[str], root: Path, index: Path
) -> None:
    code, out, _ = run(capsys, root, "--index", str(index), "--command", "alpha")

    assert code == 0
    assert [line.split()[1].rstrip(":") for line in out[:-1]] == [
        "alpha-exec",
        "alpha-static",
        "alpha-skip",
    ]


def test_unknown_command_gives_exit_2(
    capsys: pytest.CaptureFixture[str], root: Path, index: Path
) -> None:
    code, out, err = run(capsys, root, "--index", str(index), "--command", "nope")

    assert (code, out, err) == (2, [], ["error: no curated command: nope"])


def test_stats_counts_modes_without_opening_the_index(
    capsys: pytest.CaptureFixture[str], root: Path, tmp_path: Path
) -> None:
    code, out, err = run(capsys, root, "--index", str(tmp_path / "missing.db"), "--stats")

    assert (code, err) == (0, [])
    assert out == ["examples: 4", "exec: 1 (25.0%)", "static: 2 (50.0%)", "skip: 1 (25.0%)"]


def test_stats_honours_command(
    capsys: pytest.CaptureFixture[str], root: Path, tmp_path: Path
) -> None:
    _, out, _ = run(
        capsys, root, "--index", str(tmp_path / "x.db"), "--stats", "--command", "alpha"
    )

    assert out == ["examples: 3", "exec: 1 (33.3%)", "static: 1 (33.3%)", "skip: 1 (33.3%)"]


def test_stats_with_tldr_is_a_usage_error(root: Path, tmp_path: Path) -> None:
    with pytest.raises(SystemExit) as caught:
        main(["--index", str(tmp_path / "x.db"), "--stats", "--source", "tldr"], content_root=root)

    assert caught.value.code == 2


def test_missing_index_is_reported(
    capsys: pytest.CaptureFixture[str], root: Path, tmp_path: Path
) -> None:
    missing = tmp_path / "missing.db"

    code, out, err = run(capsys, root, "--index", str(missing))

    assert (code, out) == (2, [])
    assert err == [f"error: index missing: {missing}", "hint: run leva --rebuild"]


def test_invalid_content_is_reported(
    capsys: pytest.CaptureFixture[str], root: Path, index: Path
) -> None:
    write_command(root, "bad", "schema: 1\nkind: nope\n")

    code, out, err = run(capsys, root, "--index", str(index))

    assert (code, out) == (2, [])
    assert err[0].startswith("error: commands/")


def test_min_macos_must_be_a_version(root: Path, index: Path) -> None:
    with pytest.raises(SystemExit) as caught:
        main(["--index", str(index), "--min-macos", "x"], content_root=root)

    assert caught.value.code == 2


def test_min_macos_above_the_example_runs_it(
    capsys: pytest.CaptureFixture[str], root: Path, index: Path
) -> None:
    code, out, _ = run(
        capsys, root, "--index", str(index), "--command", "beta", "--min-macos", "99.1"
    )

    assert code == 0
    assert out[0] == "pass beta-static: ok"


def test_tldr_source_checks_pages_statically(
    capsys: pytest.CaptureFixture[str], root: Path, index: Path
) -> None:
    write_tldr(root, ("ls", ("ls -l", "ls -h")))

    code, out, _ = run(capsys, root, "--index", str(index), "--source", "tldr")

    assert code == 0
    assert out == [
        "pass ls-tldr-1: ok",
        "pass ls-tldr-2: ok",
        "2 examples: 2 passed, 0 failed, 0 skipped",
    ]


def test_tldr_source_fails_on_an_undocumented_flag(
    capsys: pytest.CaptureFixture[str], root: Path, index: Path
) -> None:
    write_tldr(root, ("ls", ("ls -Z",)))

    code, out, _ = run(capsys, root, "--index", str(index), "--source", "tldr")

    assert code == 1
    assert out[0] == "fail ls-tldr-1: undocumented flag for ls: -Z"


def test_unknown_tldr_page_gives_exit_2(
    capsys: pytest.CaptureFixture[str], root: Path, index: Path
) -> None:
    write_tldr(root, ("ls", ("ls -l",)))

    code, _, err = run(capsys, root, "--index", str(index), "--source", "tldr", "--command", "nope")

    assert (code, err) == (2, ["error: no tldr page: nope"])


# --- _report ---------------------------------------------------------------------------------


def curated(root: Path) -> list[CuratedCommand]:
    return [
        record for record in CuratedYamlProvider(root).load() if isinstance(record, CuratedCommand)
    ]


def test_mode_stats_counts_and_shares(root: Path) -> None:
    stats = mode_stats(curated(root))

    assert stats == ModeStats(exec_examples=1, static_examples=2, skip_examples=1)
    assert stats.total == 4
    assert stats.exec_share == 0.25
    assert stats.skip_share == 0.25


def test_mode_stats_of_nothing_is_zero() -> None:
    stats = mode_stats([])

    assert (stats.total, stats.exec_share, stats.skip_share) == (0, 0.0, 0.0)
    assert format_stats(stats) == [
        "examples: 0",
        "exec: 0 (0.0%)",
        "static: 0 (0.0%)",
        "skip: 0 (0.0%)",
    ]


def test_format_stats_uses_one_decimal() -> None:
    assert format_stats(ModeStats(5, 3, 0)) == [
        "examples: 8",
        "exec: 5 (62.5%)",
        "static: 3 (37.5%)",
        "skip: 0 (0.0%)",
    ]


def test_curated_jobs_keep_order_and_filter(root: Path) -> None:
    commands = curated(root)

    assert [(name, spec.id) for name, spec in curated_jobs(commands)] == [
        ("alpha", "alpha-exec"),
        ("alpha", "alpha-static"),
        ("alpha", "alpha-skip"),
        ("beta", "beta-static"),
    ]
    assert [name for name, _ in curated_jobs(commands, "beta")] == ["beta"]
    assert curated_jobs(commands, "nope") == []


def test_tldr_jobs_are_static_and_filter(root: Path) -> None:
    write_tldr(root, ("ls", ("ls -l", "ls -h")), ("rm", ("rm -f x",)))
    pages: list[TldrPage] = list(TldrSnapshotProvider(root).load())

    jobs = tldr_jobs(pages)

    assert [(name, spec.id, spec.cmd, spec.verify.mode) for name, spec in jobs] == [
        ("ls", "ls-tldr-1", "ls -l", "static"),
        ("ls", "ls-tldr-2", "ls -h", "static"),
        ("rm", "rm-tldr-1", "rm -f x", "static"),
    ]
    assert [spec.id for _, spec in tldr_jobs(pages, "rm")] == ["rm-tldr-1"]
    assert tldr_jobs(pages, "nope") == []


def test_format_result_and_summary() -> None:
    results = [
        VerifyResult("a", "pass", "ok", 0.0),
        VerifyResult("b", "fail", "exit 1, expected 0", 0.0),
        VerifyResult("c", "skip", "why", 0.0),
        VerifyResult("d", "pass", "ok", 0.0),
    ]

    assert format_result(results[1]) == "fail b: exit 1, expected 0"
    assert format_summary(results) == "4 examples: 2 passed, 1 failed, 1 skipped"
