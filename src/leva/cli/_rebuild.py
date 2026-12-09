"""Build the index headless with line progress on stderr (D-014)."""

from __future__ import annotations

from typing import TYPE_CHECKING, TextIO

from leva.cli._wiring import configured_builder
from leva.paths import LevaPaths

if TYPE_CHECKING:
    from leva.cli._runtime import Runtime


class LineProgress:
    """A `ProgressSink` that writes one line per phase start and per warning to a text stream."""

    def __init__(self, stream: TextIO) -> None:
        self._stream = stream

    def phase(self, name: str, total: int | None) -> None:
        """Write ``<name>...``, or ``<name> (<total>)...`` when the size is known."""
        size = "" if total is None else f" ({total})"
        print(f"{name}{size}...", file=self._stream)

    def advance(self, n: int = 1) -> None:
        """Ignore the advance: a line per unit would flood a log."""

    def warn(self, message: str) -> None:
        """Write ``warning: <message>``."""
        print(f"warning: {message}", file=self._stream)


def rebuild(paths: LevaPaths, runtime: Runtime) -> int:
    """Build the index into `paths.index_db` whatever its staleness, reporting on stderr.

    After the build, one ``skipped <label>: <reason>`` line per skipped item and a ``built``
    summary line. Nothing goes to stdout.

    Returns:
        0; failures raise.

    Raises:
        ConfigError: `config.toml` is invalid.
        IngestError: The build failed, the lock is busy or `manpath`/`sw_vers` failed.
        KeyboardInterrupt: Ctrl-C; the old index is untouched.
    """
    builder = configured_builder(paths, runtime)
    report = builder.build(paths.index_db, LineProgress(runtime.stderr))
    for label, reason in report.skipped:
        print(f"skipped {label}: {reason}", file=runtime.stderr)
    print(
        f"built {paths.index_db}: {report.entries} entries, {report.curated} curated, "
        f"{len(report.skipped)} skipped in {report.seconds:.1f}s",
        file=runtime.stderr,
    )
    return 0
