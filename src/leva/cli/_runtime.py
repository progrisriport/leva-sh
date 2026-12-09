"""Describe what `main` reads from the process, so tests can run it against their own."""

from __future__ import annotations

import os
import sys
from collections.abc import Callable, Mapping
from dataclasses import dataclass, field
from pathlib import Path
from typing import TextIO, TypeAlias

from leva.clipboard import Clipboard, PbcopyClipboard
from leva.tui import LevaApp

AppRunner: TypeAlias = Callable[[LevaApp], "int | None"]


def run_app(app: LevaApp) -> int | None:
    """Run the Textual app in this terminal and return its exit code."""
    return app.run()


@dataclass(frozen=True, slots=True)
class Runtime:
    """What `main` reads from the process.

    Attributes:
        env: The environment; only `LEVA_HOME` is consulted (through `LevaPaths`).
        home: The user's home directory.
        stdout: Where plain output goes.
        stderr: Where errors go.
        interactive: Whether stdin and stdout are both terminals.
        run_app: Runs a Textual app and returns its exit code.
        clipboard: Where the app copies examples.
    """

    env: Mapping[str, str]
    home: Path
    stdout: TextIO
    stderr: TextIO
    interactive: bool
    run_app: AppRunner = run_app
    clipboard: Clipboard = field(default_factory=PbcopyClipboard)

    @classmethod
    def from_process(cls) -> Runtime:
        """Read the real process: environment, home, standard streams and TTY state."""
        return cls(
            env=dict(os.environ),
            home=Path.home(),
            stdout=sys.stdout,
            stderr=sys.stderr,
            interactive=sys.stdin.isatty() and sys.stdout.isatty(),
        )
