"""Harness for CLI tests: a `Runtime` over string streams whose app runner records the app."""

from __future__ import annotations

import io
import os
from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field
from pathlib import Path

from leva.cli import Runtime
from leva.clipboard import Clipboard, FakeClipboard
from leva.config import LevaConfig
from leva.ingest import BuildReport, CancelToken, ProgressSink, Staleness
from leva.tui import LevaApp

DEFAULT_REPORT = BuildReport(2, 1, (("x(1)", "unreadable"),), 1, 2.5, "d" * 64)


class FakeIndexBuilder:
    """Builder for CLI tests: fixed staleness; `build` replays progress, returns or raises."""

    def __init__(
        self,
        staleness: Staleness = Staleness.FRESH,
        *,
        report: BuildReport | None = None,
        error: BaseException | None = None,
        warnings: Sequence[str] = (),
    ) -> None:
        self._staleness = staleness
        self._report = DEFAULT_REPORT if report is None else report
        self._error = error
        self._warnings = tuple(warnings)
        self.staleness_calls: list[Path] = []
        self.build_calls: list[Path] = []

    def staleness(self, index_db: Path) -> Staleness:
        """Record the call and return the fixed staleness."""
        self.staleness_calls.append(index_db)
        return self._staleness

    def build(
        self, target: Path, progress: ProgressSink, *, cancel: CancelToken | None = None
    ) -> BuildReport:
        """Record `target`, replay the progress, then raise the error or return the report."""
        self.build_calls.append(target)
        progress.phase("scan", None)
        progress.phase("write", 2)
        progress.advance(2)
        for message in self._warnings:
            progress.warn(message)
        if self._error is not None:
            raise self._error
        return self._report


@dataclass
class CliHarness:
    """A runtime for `main` plus what it wrote and which apps it was asked to run."""

    runtime: Runtime
    stdout: io.StringIO
    stderr: io.StringIO
    apps: list[LevaApp] = field(default_factory=list)
    builder: FakeIndexBuilder = field(default_factory=FakeIndexBuilder)
    configs: list[LevaConfig] = field(default_factory=list)


def cli_harness(
    *,
    interactive: bool = False,
    exit_code: int | None = 0,
    env: Mapping[str, str] | None = None,
    clipboard: Clipboard | None = None,
    raise_in_app: BaseException | None = None,
    builder: FakeIndexBuilder | None = None,
) -> CliHarness:
    """Build a harness; `env` defaults to the process environment set by the `clean_env` fixture.

    The app runner records each app, then raises `raise_in_app` when given, else returns
    `exit_code`. The runtime's builder factory records each config in `configs` and returns
    `builder` (a fresh `FakeIndexBuilder` by default).
    """
    env = dict(os.environ) if env is None else env
    stdout, stderr = io.StringIO(), io.StringIO()
    apps: list[LevaApp] = []
    configs: list[LevaConfig] = []
    fake = FakeIndexBuilder() if builder is None else builder

    def make_builder(config: LevaConfig, _env: Mapping[str, str]) -> FakeIndexBuilder:
        configs.append(config)
        return fake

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
        make_builder=make_builder,
    )
    return CliHarness(runtime, stdout, stderr, apps, fake, configs)
