"""Command line of the verifier: ``python -m leva.verify --index PATH`` (T-7.4, D-060)."""

from __future__ import annotations

import argparse
import re
import sys
import tempfile
from collections.abc import Sequence
from pathlib import Path
from typing import Final

from leva.content import CuratedYamlProvider, TldrSnapshotProvider, default_root
from leva.model import LevaError
from leva.repo import Repository
from leva.store import open_readonly
from leva.verify import (
    Job,
    Verifier,
    VerifyResult,
    curated_jobs,
    format_result,
    format_stats,
    format_summary,
    mode_stats,
    tldr_jobs,
)

_VERSION: Final = re.compile(r"[0-9]+(\.[0-9]+){0,2}")
_SOURCES: Final = ("curated", "tldr")
_USAGE_ERROR: Final = 2


def _emit(line: str, *, error: bool = False) -> None:
    print(line, file=sys.stderr if error else sys.stdout)


def _macos_version(text: str) -> str:
    if _VERSION.fullmatch(text) is None:
        raise argparse.ArgumentTypeError(f"not a macOS version: {text!r}")
    return text


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="python -m leva.verify", description="Verify curated examples (D-016, D-060)."
    )
    parser.add_argument("--index", required=True, type=Path, help="path of the index database")
    parser.add_argument("--command", help="verify only this command")
    parser.add_argument("--source", choices=_SOURCES, default="curated")
    parser.add_argument(
        "--min-macos", type=_macos_version, help="treat the current macOS as this version"
    )
    parser.add_argument("--stats", action="store_true", help="count the verify modes and exit")
    return parser


def _jobs(args: argparse.Namespace, root: Path) -> list[Job]:
    if args.source == "tldr":
        return tldr_jobs(TldrSnapshotProvider(root).load(), args.command)
    return curated_jobs(CuratedYamlProvider(root).load(), args.command)


def _run(jobs: Sequence[Job], index: Path, macos: str | None) -> list[VerifyResult]:
    repo = Repository(open_readonly(index))
    try:
        with tempfile.TemporaryDirectory(prefix="leva-verify-") as workdir:
            verifier = Verifier(repo, workdir=Path(workdir), macos=macos)
            return [verifier.verify(name, spec) for name, spec in jobs]
    finally:
        repo.close()


def _print_stats(args: argparse.Namespace, root: Path) -> int:
    commands = [
        item for item in CuratedYamlProvider(root).load() if args.command in (None, item.name)
    ]
    for line in format_stats(mode_stats(commands)):
        _emit(line)
    return 0


def _verify(args: argparse.Namespace, root: Path) -> int:
    jobs = _jobs(args, root)
    if not jobs and args.command is not None:
        kind = "tldr page" if args.source == "tldr" else "curated command"
        _emit(f"error: no {kind}: {args.command}", error=True)
        return _USAGE_ERROR
    results = _run(jobs, args.index, args.min_macos)
    for result in results:
        _emit(format_result(result))
    _emit(format_summary(results))
    return 1 if any(result.status == "fail" for result in results) else 0


def main(argv: Sequence[str] | None = None, *, content_root: Path | None = None) -> int:
    """Run the verifier and return the exit status.

    Args:
        argv: Arguments; ``sys.argv[1:]`` when ``None``.
        content_root: Content root; the bundled one when ``None`` (tests only).

    Returns:
        0 when no example failed, 1 when one failed, 2 for a usage or environment error
        (unknown command, unreadable content, missing index). Invalid arguments exit through
        argparse with status 2.
    """
    parser = _parser()
    args = parser.parse_args(argv)
    if args.stats and args.source == "tldr":
        parser.error("--stats counts curated examples only")
    root = default_root() if content_root is None else content_root
    try:
        return _print_stats(args, root) if args.stats else _verify(args, root)
    except LevaError as exc:
        _emit(f"error: {exc.message}", error=True)
        if exc.hint:
            _emit(f"hint: {exc.hint}", error=True)
        return _USAGE_ERROR


if __name__ == "__main__":
    raise SystemExit(main())
