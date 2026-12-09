"""Run the `leva` command: dispatch the invocation and map failures to exit codes."""

from __future__ import annotations

import logging
import sys
from collections.abc import Sequence
from typing import Final

import leva
from leva.cli._args import Invocation, parse_args
from leva.cli._doctor import run_doctor
from leva.cli._logging import log_to_file
from leva.cli._rebuild import rebuild
from leva.cli._runtime import Runtime
from leva.cli._wiring import create_app, open_library, start_target
from leva.content import content_version, default_root
from leva.model import LevaError
from leva.paths import LevaPaths
from leva.tui import about_text

NOT_INTERACTIVE: Final = "leva needs an interactive terminal"
EXIT_OK: Final = 0
EXIT_ERROR: Final = 1
EXIT_USAGE: Final = 2
EXIT_INTERRUPTED: Final = 130

_log = logging.getLogger("leva.cli")


def _print_version(runtime: Runtime) -> int:
    version = content_version(default_root())[:12]
    print(f"leva {leva.__version__} (content {version})", file=runtime.stdout)
    return EXIT_OK


def _about(paths: LevaPaths, runtime: Runtime) -> int:
    """Print the About text; without an index file the index group says so."""
    if not paths.index_db.exists():
        text = about_text(leva.__version__, None, None)
    else:
        library = open_library(paths.index_db)
        try:
            text = about_text(leva.__version__, library.meta(), library.stats())
        finally:
            library.close()
    print(text.plain, file=runtime.stdout)
    return EXIT_OK


def _tui(inv: Invocation, paths: LevaPaths, runtime: Runtime) -> int:
    app = create_app(start_target(inv.query), paths, runtime)
    code = runtime.run_app(app)
    return EXIT_OK if code is None else code


def _dispatch(inv: Invocation, runtime: Runtime) -> int:
    if inv.action == "version":
        return _print_version(runtime)
    if inv.action == "tui" and not runtime.interactive:
        print(NOT_INTERACTIVE, file=runtime.stderr)
        return EXIT_USAGE
    paths = LevaPaths.resolve(runtime.env, runtime.home)
    with log_to_file(paths.log_dir):
        try:
            if inv.action == "about":
                return _about(paths, runtime)
            if inv.action == "rebuild":
                return rebuild(paths, runtime)
            if inv.action == "doctor":
                return run_doctor(paths, runtime, offline=inv.offline)
            return _tui(inv, paths, runtime)
        except LevaError as exc:
            hint = f" (hint: {exc.hint})" if exc.hint else ""
            _log.error("%s%s", exc.message, hint, exc_info=True)
            raise


def _report(error: LevaError, runtime: Runtime) -> None:
    print(f"error: {error.message}", file=runtime.stderr)
    if error.hint:
        print(f"hint: {error.hint}", file=runtime.stderr)


def main(argv: Sequence[str] | None = None, *, runtime: Runtime | None = None) -> int:
    """Run `leva` and return its exit status.

    Exit codes: 0 ok, 1 runtime error (`LevaError`), 2 usage error or no interactive terminal,
    130 interrupted by Ctrl-C. Errors print `error: <message>` and, when set, `hint: <hint>` on
    stderr; details go to the log file.

    Args:
        argv: The arguments after the program name; None reads `sys.argv[1:]`.
        runtime: What to read from the process; None reads the real one.

    Returns:
        The exit status.
    """
    runtime = Runtime.from_process() if runtime is None else runtime
    parsed = parse_args(
        sys.argv[1:] if argv is None else argv, stdout=runtime.stdout, stderr=runtime.stderr
    )
    if isinstance(parsed, int):
        return parsed
    try:
        return _dispatch(parsed, runtime)
    except LevaError as exc:
        _report(exc, runtime)
        return EXIT_ERROR
    except KeyboardInterrupt:
        return EXIT_INTERRUPTED
