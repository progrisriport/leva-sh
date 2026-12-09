"""Parse the command line into an `Invocation` without touching the process streams."""

from __future__ import annotations

import argparse
from collections.abc import Sequence
from dataclasses import dataclass
from typing import TYPE_CHECKING, Literal, NoReturn, TextIO, TypeAlias

if TYPE_CHECKING:
    from _typeshed import SupportsWrite

Action: TypeAlias = Literal["tui", "about", "version", "rebuild", "doctor"]
_FLAG_ACTIONS: tuple[Literal["about", "version", "rebuild"], ...] = ("about", "version", "rebuild")

_DESCRIPTION = "A terminal encyclopedia of shell commands."
_DOCTOR_DESCRIPTION = "check the installation"
_EPILOG = f"commands:\n  leva doctor [--offline]  {_DOCTOR_DESCRIPTION}"


@dataclass(frozen=True, slots=True)
class Invocation:
    """What the command line asks for.

    Attributes:
        action: What to run.
        query: For "tui", the query words joined by one space ("" when none).
        offline: For "doctor", run only the checks that need no man pages and no index.
    """

    action: Action
    query: str = ""
    offline: bool = False


class _ParserExitError(Exception):
    """Raised by the parser instead of `SystemExit`; carries the exit status."""

    def __init__(self, status: int) -> None:
        super().__init__(status)
        self.status = status


class _Parser(argparse.ArgumentParser):
    """`ArgumentParser` that writes only to the streams it was given and never exits."""

    def __init__(
        self,
        stdout: TextIO,
        stderr: TextIO,
        *,
        prog: str = "leva",
        description: str = _DESCRIPTION,
        epilog: str | None = None,
    ) -> None:
        super().__init__(
            prog=prog,
            description=description,
            epilog=epilog,
            formatter_class=argparse.RawDescriptionHelpFormatter,
        )
        self._stdout = stdout
        self._stderr = stderr

    def print_help(self, file: SupportsWrite[str] | None = None) -> None:
        super().print_help(self._stdout if file is None else file)

    def print_usage(self, file: SupportsWrite[str] | None = None) -> None:
        super().print_usage(self._stdout if file is None else file)

    def error(self, message: str) -> NoReturn:
        self.print_usage(self._stderr)
        self.exit(2, f"{self.prog}: error: {message}\n")

    def exit(self, status: int = 0, message: str | None = None) -> NoReturn:
        if message:
            self._stderr.write(message)
        raise _ParserExitError(status)


def _build_parser(stdout: TextIO, stderr: TextIO) -> _Parser:
    parser = _Parser(stdout, stderr, epilog=_EPILOG)
    parser.add_argument("query", nargs=argparse.REMAINDER, help="words to search for or open")
    group = parser.add_mutually_exclusive_group()
    group.add_argument(
        "--about",
        action="store_true",
        help="show version, index facts, licences and attribution",
    )
    group.add_argument("--version", action="store_true", help="show the leva and content versions")
    group.add_argument(
        "--rebuild", action="store_true", help="build the index again, without the TUI"
    )
    return parser


def _build_doctor_parser(stdout: TextIO, stderr: TextIO) -> _Parser:
    parser = _Parser(stdout, stderr, prog="leva doctor", description=_DOCTOR_DESCRIPTION)
    parser.add_argument(
        "--offline",
        action="store_true",
        help="only the checks that need no man pages and no index",
    )
    return parser


def _query_words(words: list[str]) -> list[str]:
    """Drop a leading `--` that some Python versions leave in the remainder."""
    return words[1:] if words[:1] == ["--"] else words


def _invocation(parser: _Parser, namespace: argparse.Namespace) -> Invocation:
    words = _query_words(namespace.query)
    action = next((name for name in _FLAG_ACTIONS if getattr(namespace, name)), None)
    if action is None:
        return Invocation("tui", " ".join(words))
    if words:
        parser.error(f"--{action} takes no query")
    return Invocation(action)


def parse_args(argv: Sequence[str], *, stdout: TextIO, stderr: TextIO) -> Invocation | int:
    """Parse `argv` (without the program name).

    Options are recognised only before the first query word, so `leva ls -la` is the query
    `ls -la`. Never raises `SystemExit` and never writes to `sys.stdout` or `sys.stderr`.

    Args:
        argv: The arguments after the program name.
        stdout: Where `--help` is printed.
        stderr: Where the usage and the error of a usage error are printed.

    Returns:
        The invocation, or the exit status argparse asked for: 0 after `--help`, 2 after a
        usage error.
    """
    try:
        if argv and argv[0] == "doctor":
            doctor = _build_doctor_parser(stdout, stderr)
            return Invocation("doctor", offline=doctor.parse_args(list(argv[1:])).offline)
        parser = _build_parser(stdout, stderr)
        return _invocation(parser, parser.parse_args(list(argv)))
    except _ParserExitError as exc:
        return exc.status
