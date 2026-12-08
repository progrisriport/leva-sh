"""Select the examples to verify, count their modes and format result lines (T-7.4, D-060)."""

from __future__ import annotations

from collections.abc import Iterable, Sequence
from dataclasses import dataclass
from typing import TypeAlias

from leva.content import CuratedCommand, ExampleSpec, TldrPage, VerifySpec
from leva.verify._exec import VerifyResult

Job: TypeAlias = tuple[str, ExampleSpec]


def curated_jobs(commands: Iterable[CuratedCommand], command: str | None = None) -> list[Job]:
    """Return ``(command name, example)`` for every curated example, in order.

    Args:
        commands: Curated commands.
        command: Keep only the command with this name; all when ``None``.
    """
    return [
        (item.name, example)
        for item in commands
        if command is None or item.name == command
        for example in item.examples
    ]


def tldr_jobs(pages: Iterable[TldrPage], command: str | None = None) -> list[Job]:
    """Return a static job for every tldr example, in order.

    Args:
        pages: tldr pages.
        command: Keep only the page with this name; all when ``None``.
    """
    return [
        (page.name, ExampleSpec(example.id, example.desc, example.cmd, VerifySpec(mode="static")))
        for page in pages
        if command is None or page.name == command
        for example in page.to_examples()
    ]


@dataclass(frozen=True, slots=True)
class ModeStats:
    """How many examples use each verify mode.

    Attributes:
        exec_examples: Examples run in the sandbox.
        static_examples: Examples checked against the index.
        skip_examples: Examples never run.
    """

    exec_examples: int
    static_examples: int
    skip_examples: int

    @property
    def total(self) -> int:
        """Return the number of examples."""
        return self.exec_examples + self.static_examples + self.skip_examples

    @property
    def exec_share(self) -> float:
        """Return the share of exec examples, ``0.0`` without examples."""
        return self.exec_examples / self.total if self.total else 0.0

    @property
    def static_share(self) -> float:
        """Return the share of static examples, ``0.0`` without examples."""
        return self.static_examples / self.total if self.total else 0.0

    @property
    def skip_share(self) -> float:
        """Return the share of skip examples, ``0.0`` without examples."""
        return self.skip_examples / self.total if self.total else 0.0


def mode_stats(commands: Iterable[CuratedCommand]) -> ModeStats:
    """Count the verify modes of the examples of `commands`."""
    modes = [example.verify.mode for item in commands for example in item.examples]
    return ModeStats(modes.count("exec"), modes.count("static"), modes.count("skip"))


def format_stats(stats: ModeStats) -> list[str]:
    """Return the lines of ``--stats``: the total, then count and share per mode."""
    return [
        f"examples: {stats.total}",
        f"exec: {stats.exec_examples} ({stats.exec_share:.1%})",
        f"static: {stats.static_examples} ({stats.static_share:.1%})",
        f"skip: {stats.skip_examples} ({stats.skip_share:.1%})",
    ]


def format_result(result: VerifyResult) -> str:
    """Return ``<status> <example id>: <detail>``."""
    return f"{result.status} {result.example_id}: {result.detail}"


def format_summary(results: Sequence[VerifyResult]) -> str:
    """Return ``<n> examples: <p> passed, <f> failed, <s> skipped``."""
    counts = {
        status: sum(r.status == status for r in results) for status in ("pass", "fail", "skip")
    }
    return (
        f"{len(results)} examples: {counts['pass']} passed, {counts['fail']} failed, "
        f"{counts['skip']} skipped"
    )
