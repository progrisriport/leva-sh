"""Run one shell script under ``sandbox-exec`` with a minimal environment (D-016, D-059)."""

from __future__ import annotations

import contextlib
import os
import shutil
import signal
import subprocess
from dataclasses import dataclass
from pathlib import Path
from typing import Final

from leva.model import VerificationError

SANDBOX_PROFILE: Final = """(version 1)
(allow default)
(deny network*)
(deny file-write*)
(allow file-write*
    (subpath (param "SANDBOX"))
    (literal "/dev/null")
    (literal "/dev/tty")
    (subpath "/dev/fd"))
(deny signal (target others))
"""
SHELL: Final = ("/bin/zsh", "-f", "-c")
SANDBOX_PATH: Final = "/usr/bin:/bin:/usr/sbin:/sbin"
SANDBOX_LOCALE: Final = "en_US.UTF-8"
MAX_OUTPUT: Final = 1_048_576


@dataclass(frozen=True, slots=True)
class Outcome:
    """How one script ended.

    Attributes:
        exit_code: Exit status; ``None`` when the script timed out and was killed.
        stdout: Up to `MAX_OUTPUT` bytes of standard output, decoded with replacement.
        stderr: Up to `MAX_OUTPUT` bytes of standard error, decoded with replacement.
    """

    exit_code: int | None
    stdout: str
    stderr: str


@dataclass(frozen=True, slots=True)
class Sandbox:
    """The directories of one example run and how to start a script in them.

    Attributes:
        root: Real path of ``workdir/<id>``; the only writable tree.
        sandbox_exec: Path of ``sandbox-exec``, or ``None`` to run without the OS sandbox.
    """

    root: Path
    sandbox_exec: str | None

    @property
    def home(self) -> Path:
        """``HOME`` and working directory of the script."""
        return self.root / "home"

    @property
    def tmp(self) -> Path:
        """``TMPDIR`` of the script (outside ``HOME``, so ``ls`` does not see it)."""
        return self.root / "tmp"

    def env(self) -> dict[str, str]:
        """Return the whole environment of the script (nothing is inherited)."""
        return {
            "PATH": SANDBOX_PATH,
            "LC_ALL": SANDBOX_LOCALE,
            "HOME": str(self.home),
            "TMPDIR": str(self.tmp),
        }

    def argv(self, script: str) -> list[str]:
        """Return the command line that runs `script` with ``zsh -f -c``, sandboxed if set."""
        shell = [*SHELL, script]
        if self.sandbox_exec is None:
            return shell
        profile = ["-p", SANDBOX_PROFILE, "-D", f"SANDBOX={self.root}"]
        return [self.sandbox_exec, *profile, *shell]


def prepare(workdir: Path, example_id: str, sandbox_exec: str | None) -> Sandbox:
    """Create an empty ``workdir/<example_id>/`` with ``home/`` and ``tmp/``.

    Post: anything left there by an earlier run is removed first.

    Raises:
        VerificationError: The directory cannot be cleared or created.
    """
    target = workdir / example_id
    try:
        if target.exists():
            shutil.rmtree(target)
        target.mkdir(parents=True)
        sandbox = Sandbox(target.resolve(), sandbox_exec)
        sandbox.home.mkdir()
        sandbox.tmp.mkdir()
    except OSError as exc:
        raise VerificationError(f"cannot prepare sandbox: {target}") from exc
    return sandbox


def _kill_group(proc: subprocess.Popen[bytes]) -> None:
    with contextlib.suppress(ProcessLookupError, PermissionError):
        os.killpg(proc.pid, signal.SIGKILL)
    proc.wait()


def _read(path: Path) -> str:
    with path.open("rb") as stream:
        return stream.read(MAX_OUTPUT).decode("utf-8", errors="replace")


def run_script(sandbox: Sandbox, script: str, name: str, timeout: float) -> Outcome:
    """Run `script` in `sandbox`; capture its streams into ``<root>/<name>.stdout|.stderr``.

    Post: stdin is ``/dev/null``; on timeout the script's whole process group is killed.

    Raises:
        VerificationError: The process cannot be started.
    """
    out_path = sandbox.root / f"{name}.stdout"
    err_path = sandbox.root / f"{name}.stderr"
    with out_path.open("wb") as out_file, err_path.open("wb") as err_file:
        try:
            proc = subprocess.Popen(
                sandbox.argv(script),
                stdin=subprocess.DEVNULL,
                stdout=out_file,
                stderr=err_file,
                cwd=sandbox.home,
                env=sandbox.env(),
                start_new_session=True,
                shell=False,
            )
        except OSError as exc:
            raise VerificationError(f"cannot start: {sandbox.argv(script)[0]}") from exc
        try:
            exit_code: int | None = proc.wait(timeout=timeout)
        except subprocess.TimeoutExpired:
            _kill_group(proc)
            exit_code = None
    return Outcome(exit_code, _read(out_path), _read(err_path))
