"""Measure how long `leva` takes to show its header (T-11.1, NFR-1).

Usage: ``python -m tools.bench_startup [--runs N] [--home DIR]``. Starts the installed `leva` in a
pseudo-terminal several times and times each start from the spawn to the header tagline on the
screen. Without ``--home`` the index of this Mac is first built in a temporary `LEVA_HOME`; DIR must
hold a fresh index, or the time is that of the build screen. Exit status 0 when the median is within
the budget, 1 when it is not or `leva` fails.
"""

from __future__ import annotations

import argparse
import fcntl
import os
import pty
import select
import statistics
import struct
import subprocess
import sys
import tempfile
import termios
import time
from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import Final

BUDGET_SECONDS: Final = 0.300
RUNS: Final = 10
LEVA: Final = Path(sys.executable).with_name("leva")

_MARKER: Final = b"less effort, more thought"
_ROWS_COLS: Final = (40, 120)
_TIMEOUT_SECONDS: Final = 10.0
_READ_BYTES: Final = 65536


class StartupError(Exception):
    """The command ended, or the timeout passed, before the header appeared."""


def _read_until(fd: int, marker: bytes, deadline: float) -> None:
    """Read `fd` until `marker` was seen; raise `StartupError` at its end or at `deadline`."""
    seen = b""
    while marker not in seen:
        left = deadline - time.perf_counter()
        if left <= 0 or not select.select([fd], [], [], left)[0]:
            raise StartupError(f"no header in time; last output: {seen[-200:]!r}")
        try:
            chunk = os.read(fd, _READ_BYTES)
        except OSError:  # Linux reports the closed terminal as EIO, macOS as an empty read
            chunk = b""
        if not chunk:
            raise StartupError(f"ended before the header; last output: {seen[-200:]!r}")
        seen += chunk


def time_to_header(
    command: Sequence[str],
    env: Mapping[str, str],
    *,
    marker: bytes = _MARKER,
    timeout: float = _TIMEOUT_SECONDS,
) -> float:
    """Start `command` in a new 120x40 terminal and return the seconds until `marker` is written.

    The process is killed before returning.

    Raises:
        StartupError: The command ended or `timeout` passed first.
    """
    master, slave = pty.openpty()
    try:
        fcntl.ioctl(slave, termios.TIOCSWINSZ, struct.pack("HHHH", *_ROWS_COLS, 0, 0))
        started = time.perf_counter()
        process = subprocess.Popen(
            list(command),
            stdin=slave,
            stdout=slave,
            stderr=slave,
            env={**env, "TERM": "xterm-256color"},
            start_new_session=True,
        )
        os.close(slave)
        slave = -1
        try:
            _read_until(master, marker, started + timeout)
            return time.perf_counter() - started
        finally:
            process.kill()
            process.wait()
    finally:
        os.close(master)
        if slave != -1:
            os.close(slave)


def measure(home: Path, env: Mapping[str, str], runs: int = RUNS) -> list[float]:
    """Return the startup times of `runs` starts over the index in `home`, after one warm-up.

    The starts load compiled modules, as an installed `leva` does: the warm-up writes them to a
    temporary directory, whatever `PYTHONDONTWRITEBYTECODE` says.
    """
    child = {key: value for key, value in env.items() if key != "PYTHONDONTWRITEBYTECODE"}
    with tempfile.TemporaryDirectory(prefix="leva-pycache-") as cache:
        child |= {"LEVA_HOME": str(home), "PYTHONPYCACHEPREFIX": cache}
        times = [time_to_header([str(LEVA)], child) for _ in range(runs + 1)]
    return times[1:]


def _report(times: Sequence[float]) -> int:
    median = statistics.median(times)
    print(
        f"startup over {len(times)} runs: median {median * 1000:.0f} ms, "
        f"min {min(times) * 1000:.0f} ms, max {max(times) * 1000:.0f} ms "
        f"(budget {BUDGET_SECONDS * 1000:.0f} ms)"
    )
    return 0 if median <= BUDGET_SECONDS else 1


def main(argv: Sequence[str] | None = None) -> int:
    """Run the benchmark and return the exit status."""
    parser = argparse.ArgumentParser(description="Measure the startup time of leva (NFR-1).")
    parser.add_argument("--runs", type=int, default=RUNS, help="number of measured starts")
    parser.add_argument("--home", type=Path, help="LEVA_HOME with a fresh index")
    args = parser.parse_args(argv)
    env = dict(os.environ)
    try:
        if args.home is not None:
            return _report(measure(args.home, env, args.runs))
        with tempfile.TemporaryDirectory(prefix="leva-bench-") as temp:
            child = {**env, "LEVA_HOME": temp}
            subprocess.run([str(LEVA), "--rebuild"], env=child, check=True, capture_output=True)
            return _report(measure(Path(temp), env, args.runs))
    except (StartupError, subprocess.CalledProcessError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
