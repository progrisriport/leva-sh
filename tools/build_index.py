"""Build this Mac's index headless for development (T-7.4, D-060).

Usage: ``python -m tools.build_index --out PATH [--force]``. Builds the index of the installed man
pages, executables and bundled content into PATH unless it is already fresh; it is what
``make verify`` runs before ``python -m leva.verify``. Probe warnings, skipped items and a one-line
summary go to stderr. Exit status 0 on success, 1 on a build error.
"""

from __future__ import annotations

import argparse
import os
import sys
from collections.abc import Callable, Mapping, Sequence
from datetime import UTC, datetime
from pathlib import Path
from typing import Protocol

import leva
from leva.config import LevaConfig
from leva.content import CuratedYamlProvider, TldrSnapshotProvider, default_root
from leva.ingest import BuildReport, IndexBuilder, ProgressSink, Staleness
from leva.manparse import MandocRenderer
from leva.model import LevaError
from leva.sources import (
    DEFAULT_BIN_DIRS,
    ExecutableScanner,
    ManPageLocator,
    SystemInfo,
    discover_man_dirs,
    run_manpath,
)


class Builder(Protocol):
    """The part of `IndexBuilder` this tool uses."""

    def staleness(self, index_db: Path) -> Staleness:
        """Compare the index at `index_db` with the current state."""
        ...

    def build(self, target: Path, progress: ProgressSink) -> BuildReport:
        """Build the index into `target`."""
        ...


class _WarningProgress:
    """A `ProgressSink` that prints each warning to stderr and ignores the rest."""

    def phase(self, name: str, total: int | None) -> None:
        """Ignore the phase."""

    def advance(self, n: int = 1) -> None:
        """Ignore the advance."""

    def warn(self, message: str) -> None:
        """Print the warning."""
        print(f"warning: {message}", file=sys.stderr)


def make_builder(env: Mapping[str, str]) -> IndexBuilder:
    """Return a builder over this Mac's man pages, executables and bundled content (D-056)."""
    config = LevaConfig()
    root = default_root()
    return IndexBuilder(
        executables=ExecutableScanner(DEFAULT_BIN_DIRS),
        man=ManPageLocator(discover_man_dirs(run_manpath(env)), config.sections),
        renderer=MandocRenderer(),
        providers=(CuratedYamlProvider(root), TldrSnapshotProvider(root)),
        system=SystemInfo.detect(),
        config_digest=config.digest(),
        clock=lambda: datetime.now(UTC),
        leva_version=leva.__version__,
        content_root=root,
    )


def _report(out: Path, report: BuildReport) -> None:
    for label, reason in report.skipped:
        print(f"skipped {label}: {reason}", file=sys.stderr)
    print(
        f"built {out}: {report.entries} entries, {report.curated} curated, "
        f"{len(report.skipped)} skipped in {report.seconds:.1f}s",
        file=sys.stderr,
    )


def main(
    argv: Sequence[str] | None = None,
    *,
    env: Mapping[str, str] | None = None,
    builder_factory: Callable[[Mapping[str, str]], Builder] = make_builder,
) -> int:
    """Build the index unless it is fresh; return the exit status."""
    parser = argparse.ArgumentParser(description="Build the Leva index headless (D-060).")
    parser.add_argument("--out", required=True, type=Path, help="path of the index database")
    parser.add_argument("--force", action="store_true", help="rebuild even when the index is fresh")
    args = parser.parse_args(argv)
    try:
        builder = builder_factory(dict(os.environ) if env is None else env)
        if not args.force and builder.staleness(args.out) == Staleness.FRESH:
            print(f"index fresh: {args.out}", file=sys.stderr)
            return 0
        _report(args.out, builder.build(args.out, _WarningProgress()))
    except LevaError as exc:
        print(f"error: {exc.message}", file=sys.stderr)
        if exc.hint:
            print(f"hint: {exc.hint}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
