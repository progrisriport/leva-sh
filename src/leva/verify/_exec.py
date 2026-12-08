"""Verify one example: exec in the OS sandbox, static against the index, or skip (D-016, D-059)."""

from __future__ import annotations

import platform
import re
import time
from collections.abc import Callable, Mapping
from dataclasses import dataclass
from pathlib import Path
from typing import Final, Literal

from leva.content import ExampleSpec, VerifySpec
from leva.placeholders import parse
from leva.repo import Repository
from leva.verify._sandbox import Outcome, Sandbox, prepare, run_script
from leva.verify._static import StaticChecker

VerifyStatus = Literal["pass", "fail", "skip"]

SANDBOX_EXEC: Final = "/usr/bin/sandbox-exec"
DEFAULT_TIMEOUT: Final = 10.0
UNAVAILABLE: Final = "os sandbox unavailable"


@dataclass(frozen=True, slots=True)
class VerifyResult:
    """The outcome of verifying one example.

    Attributes:
        example_id: Id of the example.
        status: ``pass``, ``fail`` or ``skip``.
        detail: ``ok`` on pass, the first failed check on fail, the reason on skip.
        seconds: Time spent, from the injected clock.
    """

    example_id: str
    status: VerifyStatus
    detail: str
    seconds: float


class _CheckFailedError(Exception):
    """One check failed; carries the result detail."""

    def __init__(self, detail: str) -> None:
        super().__init__(detail)
        self.detail = detail


def _version(text: str) -> tuple[int, ...]:
    return tuple(int(part) for part in text.split("."))


def _substitute(cmd: str, bind: Mapping[str, str]) -> str:
    """Replace each ``{{name}}`` of `cmd` with ``bind[name]``, literally (no quoting).

    Raises:
        _CheckFailedError: ``unbound placeholder: <name>`` for the first name missing from `bind`.
    """
    parts: list[str] = []
    for segment in parse(cmd):
        if not segment.is_placeholder:
            parts.append(segment.text)
        elif segment.text in bind:
            parts.append(bind[segment.text])
        else:
            raise _CheckFailedError(f"unbound placeholder: {segment.text}")
    return "".join(parts)


def _first_line(text: str) -> str:
    lines = text.strip().splitlines()
    return f": {lines[0].strip()}" if lines else ""


def _check(outcome: Outcome, verify: VerifySpec, home: Path) -> None:
    if outcome.exit_code != verify.expect_exit:
        raise _CheckFailedError(
            f"exit {outcome.exit_code}, expected {verify.expect_exit}{_first_line(outcome.stderr)}"
        )
    for text in verify.stdout_contains:
        if text not in outcome.stdout:
            raise _CheckFailedError(f"stdout lacks {text!r}")
    regex = verify.stdout_regex
    if regex is not None and re.search(regex, outcome.stdout, re.MULTILINE) is None:
        raise _CheckFailedError(f"stdout does not match {regex!r}")
    for relative in verify.files_exist:
        if not (home / relative).exists():
            raise _CheckFailedError(f"missing file: {relative}")


class Verifier:
    """Verify curated examples (DITS §16).

    exec runs ``setup`` and then the command with ``zsh -f -c`` in a fresh
    ``workdir/<id>/`` under ``sandbox-exec`` (no network, no writes outside that directory,
    no signals to other processes); static checks the command text against the index; skip
    returns the reason.
    """

    def __init__(
        self,
        repo: Repository | None,
        *,
        workdir: Path,
        timeout: float = DEFAULT_TIMEOUT,
        sandbox_exec: str = SANDBOX_EXEC,
        allow_unsandboxed: bool = False,
        macos: str | None = None,
        clock: Callable[[], float] = time.monotonic,
    ) -> None:
        """Keep the settings; nothing runs and nothing is created yet.

        Args:
            repo: Index for static mode; unused by exec and skip.
            workdir: Parent of the per-example sandboxes.
            timeout: Seconds allowed for ``setup`` and for the command, each.
            sandbox_exec: Path of the ``sandbox-exec`` binary.
            allow_unsandboxed: Run without the OS sandbox when it is missing (tests only).
            macos: Current macOS version such as ``15.1``; detected when ``None``.
            clock: Monotonic clock for `VerifyResult.seconds`.

        Raises:
            ValueError: `timeout` is not positive.
        """
        if timeout <= 0:
            raise ValueError("timeout must be positive")
        self.repo = repo
        self._static = None if repo is None else StaticChecker(repo)
        self._workdir = workdir
        self._timeout = timeout
        self._sandbox_exec = sandbox_exec
        self._allow_unsandboxed = allow_unsandboxed
        self._macos = _version(macos or platform.mac_ver()[0])
        self._clock = clock

    def verify(
        self,
        command: str,  # noqa: ARG002 - DITS §16 signature; static reads the command text, not the name
        spec: ExampleSpec,
    ) -> VerifyResult:
        """Verify one example of `command`.

        Post: skip mode and a ``min_macos`` above the current version give ``skip`` and run
            nothing; a missing sandbox gives ``fail`` (``os sandbox unavailable``) unless
            unsandboxed runs are allowed.

        Raises:
            ValueError: ``static`` mode without an index.
            VerificationError: The sandbox directory cannot be prepared or a process cannot
                start.
        """
        started = self._clock()
        status, detail = self._outcome(spec)
        return VerifyResult(spec.id, status, detail, self._clock() - started)

    def _outcome(self, spec: ExampleSpec) -> tuple[VerifyStatus, str]:
        verify = spec.verify
        if verify.mode == "skip":
            return "skip", verify.reason or "skipped"
        if verify.min_macos is not None and _version(verify.min_macos) > self._macos:
            return "skip", f"needs macOS {verify.min_macos}"
        if verify.mode == "static":
            return self._static_outcome(spec)
        try:
            self._run(spec)
        except _CheckFailedError as failed:
            return "fail", failed.detail
        return "pass", "ok"

    def _static_outcome(self, spec: ExampleSpec) -> tuple[VerifyStatus, str]:
        if self._static is None:
            raise ValueError("static mode needs an index")
        detail = self._static.check(spec.cmd)
        return ("pass", "ok") if detail is None else ("fail", detail)

    def _sandbox_binary(self) -> str | None:
        if Path(self._sandbox_exec).is_file():
            return self._sandbox_exec
        if self._allow_unsandboxed:
            return None
        raise _CheckFailedError(UNAVAILABLE)

    def _run(self, spec: ExampleSpec) -> None:
        verify = spec.verify
        script = _substitute(spec.cmd, verify.bind)
        sandbox = prepare(self._workdir, spec.id, self._sandbox_binary())
        if verify.setup:
            self._run_setup(sandbox, verify.setup)
        outcome = run_script(sandbox, script, "cmd", self._timeout)
        if outcome.exit_code is None:
            raise _CheckFailedError(f"timed out after {self._timeout:g}s")
        _check(outcome, verify, sandbox.home)

    def _run_setup(self, sandbox: Sandbox, setup: str) -> None:
        outcome = run_script(sandbox, setup, "setup", self._timeout)
        if outcome.exit_code is None:
            raise _CheckFailedError(f"setup timed out after {self._timeout:g}s")
        if outcome.exit_code != 0:
            raise _CheckFailedError(
                f"setup failed: exit {outcome.exit_code}{_first_line(outcome.stderr)}"
            )
