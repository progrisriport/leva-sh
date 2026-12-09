"""Tests for the CLI argument grammar and the start target."""

from __future__ import annotations

import io

import pytest

from leva.cli._args import Invocation, parse_args
from leva.cli._wiring import start_target
from leva.tui import StartTarget


def _parse(argv: list[str]) -> tuple[Invocation | int, str, str]:
    stdout, stderr = io.StringIO(), io.StringIO()
    result = parse_args(argv, stdout=stdout, stderr=stderr)
    return result, stdout.getvalue(), stderr.getvalue()


@pytest.mark.parametrize(
    ("argv", "query"),
    [
        ([], ""),
        (["ls"], "ls"),
        (["git", "commit"], "git commit"),
        (["ls", "-la"], "ls -la"),
        (["tar", "--about"], "tar --about"),
        (["--", "-la"], "-la"),
        (["--"], ""),
    ],
)
def test_parse_args_collects_the_query_words(argv: list[str], query: str) -> None:
    result, out, err = _parse(argv)

    assert result == Invocation("tui", query)
    assert (out, err) == ("", "")


@pytest.mark.parametrize(
    ("flag", "action"), [("--version", "version"), ("--about", "about"), ("--rebuild", "rebuild")]
)
def test_parse_args_recognises_the_info_flags(flag: str, action: str) -> None:
    result, _, _ = _parse([flag])

    assert result == Invocation(action)  # type: ignore[arg-type]  # parametrised Literal


def test_parse_args_rejects_about_with_version() -> None:
    result, out, err = _parse(["--about", "--version"])

    assert result == 2
    assert "not allowed with argument" in err
    assert out == ""


@pytest.mark.parametrize("other", ["--about", "--version"])
def test_parse_args_rejects_rebuild_with_another_flag(other: str) -> None:
    result, out, err = _parse(["--rebuild", other])

    assert result == 2
    assert "not allowed with argument" in err
    assert out == ""


@pytest.mark.parametrize("flag", ["--about", "--version", "--rebuild"])
def test_parse_args_rejects_an_info_flag_with_a_query(flag: str) -> None:
    result, out, err = _parse([flag, "ls"])

    assert result == 2
    assert err.endswith(f"leva: error: {flag} takes no query\n")
    assert out == ""


@pytest.mark.parametrize("flag", ["-x", "--bogus"])
def test_parse_args_rejects_unknown_options(flag: str) -> None:
    result, out, err = _parse([flag])

    assert result == 2
    assert err.startswith("usage: leva")
    assert out == ""


def test_parse_args_lists_rebuild_in_the_help() -> None:
    _, out, _ = _parse(["--help"])

    assert "--rebuild" in out
    assert "build the index again, without the TUI" in out


@pytest.mark.parametrize("flag", ["--help", "-h"])
def test_parse_args_prints_help_on_stdout(flag: str) -> None:
    result, out, err = _parse([flag])

    assert result == 0
    assert "usage: leva" in out
    assert "--about" in out
    assert err == ""


def test_parse_args_never_writes_to_the_process_streams(capsys: pytest.CaptureFixture[str]) -> None:
    for argv in (["--about", "--version"], ["--version", "ls"], ["--bogus"], ["--help"]):
        _parse(argv)

    captured = capsys.readouterr()
    assert (captured.out, captured.err) == ("", "")


@pytest.mark.parametrize("query", ["", "   "])
def test_start_target_of_a_blank_query_is_the_search_home(query: str) -> None:
    assert start_target(query) == StartTarget("search", "")


@pytest.mark.parametrize(("query", "value"), [("  ls ", "ls"), ("git   commit", "git commit")])
def test_start_target_normalises_whitespace(query: str, value: str) -> None:
    assert start_target(query) == StartTarget("query", value)
