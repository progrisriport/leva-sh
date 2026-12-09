"""Harness for CLI tests: a `Runtime` over string streams whose app runner records the app."""

from __future__ import annotations

import io
import os
from collections.abc import Mapping
from dataclasses import dataclass, field
from pathlib import Path

from leva.cli import Runtime
from leva.clipboard import Clipboard, FakeClipboard
from leva.tui import LevaApp


@dataclass
class CliHarness:
    """A runtime for `main` plus what it wrote and which apps it was asked to run."""

    runtime: Runtime
    stdout: io.StringIO
    stderr: io.StringIO
    apps: list[LevaApp] = field(default_factory=list)


def cli_harness(
    *,
    interactive: bool = False,
    exit_code: int | None = 0,
    env: Mapping[str, str] | None = None,
    clipboard: Clipboard | None = None,
    raise_in_app: BaseException | None = None,
) -> CliHarness:
    """Build a harness; `env` defaults to the process environment set by the `clean_env` fixture.

    The app runner records each app, then raises `raise_in_app` when given, else returns
    `exit_code`.
    """
    env = dict(os.environ) if env is None else env
    stdout, stderr = io.StringIO(), io.StringIO()
    apps: list[LevaApp] = []

    def run_app(app: LevaApp) -> int | None:
        apps.append(app)
        if raise_in_app is not None:
            raise raise_in_app
        return exit_code

    runtime = Runtime(
        env=env,
        home=Path(env["HOME"]),
        stdout=stdout,
        stderr=stderr,
        interactive=interactive,
        run_app=run_app,
        clipboard=FakeClipboard() if clipboard is None else clipboard,
    )
    return CliHarness(runtime, stdout, stderr, apps)
