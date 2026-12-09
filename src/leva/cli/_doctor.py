"""Check the installation and print one plain-text line per check (`leva doctor`)."""

from __future__ import annotations

import os
import sqlite3
import sys
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path
from typing import TYPE_CHECKING, Final, Literal, TypeAlias

import leva
from leva.cli._wiring import ManDirs, default_man_dirs
from leva.config import LevaConfig, load_config
from leva.content import (
    CuratedYamlProvider,
    TldrSnapshotProvider,
    content_version,
    default_root,
)
from leva.ingest import Staleness
from leva.model import ConfigError, ContentError, IndexUnavailableError, IngestError, LevaError
from leva.paths import LevaPaths
from leva.repo import Repository
from leva.store import open_readonly

if TYPE_CHECKING:
    from leva.cli._runtime import Runtime

CheckStatus: TypeAlias = Literal["ok", "warn", "fail"]

MANDOC: Final = Path("/usr/bin/mandoc")
PBCOPY: Final = Path("/usr/bin/pbcopy")
MIN_PYTHON: Final = (3, 11)

_REBUILD_HINT: Final = "run leva --rebuild"
_FRESHNESS: Final[dict[Staleness, tuple[CheckStatus, str, str | None]]] = {
    Staleness.FRESH: ("ok", "up to date", None),
    Staleness.SYSTEM_CHANGED: ("warn", "the system changed since the build", _REBUILD_HINT),
    Staleness.VERSION_CHANGED: (
        "warn",
        "built by another leva or content version",
        "leva rebuilds it at the next launch",
    ),
    Staleness.MISSING: ("fail", "index unreadable", _REBUILD_HINT),
}


@dataclass(frozen=True, slots=True)
class Check:
    """The outcome of one doctor check.

    Attributes:
        status: `ok`, `warn` (works, but worth a look) or `fail` (broken).
        name: Short check name, e.g. `python`.
        detail: What was found.
        hint: What to do about it, or None.
    """

    status: CheckStatus
    name: str
    detail: str
    hint: str | None = None


def format_check(check: Check) -> str:
    """Return `"{status} {name}: {detail}"`, plus `" ({hint})"` when there is a hint.

    The result is one line without a trailing newline.
    """
    line = f"{check.status} {check.name}: {check.detail}"
    return line if check.hint is None else f"{line} ({check.hint})"


def _failure(name: str, error: LevaError) -> Check:
    return Check("fail", name, error.message, error.hint)


def _is_executable(path: Path) -> bool:
    return path.is_file() and os.access(path, os.X_OK)


def _check_python(version: tuple[int, int, int]) -> Check:
    text = ".".join(map(str, version))
    if version[:2] < MIN_PYTHON:
        minimum = ".".join(map(str, MIN_PYTHON))
        return Check(
            "fail",
            "python",
            f"{text} is older than {minimum}",
            f"install python {minimum} or newer",
        )
    return Check("ok", "python", text)


def _check_sqlite(connect: Callable[[str], sqlite3.Connection]) -> Check:
    version = sqlite3.sqlite_version
    try:
        conn = connect(":memory:")
        try:
            conn.execute("CREATE VIRTUAL TABLE doctor_probe USING fts5(x)")
        finally:
            conn.close()
    except sqlite3.Error:
        return Check("fail", "sqlite", f"{version}, no fts5", "use a python whose sqlite has fts5")
    return Check("ok", "sqlite", f"{version}, fts5")


def _check_content(root: Path) -> Check:
    try:
        curated = sum(1 for _ in CuratedYamlProvider(root).load())
        tldr = sum(1 for _ in TldrSnapshotProvider(root).load())
    except ContentError as exc:
        return _failure("content", exc)
    return Check("ok", "content", f"{curated} curated commands, {tldr} tldr pages")


def _check_versions(root: Path) -> Check:
    try:
        content = content_version(root)[:12]
    except LevaError as exc:
        return _failure("versions", exc)
    return Check("ok", "versions", f"leva {leva.__version__}, content {content}")


def _check_config(paths: LevaPaths, home: Path) -> tuple[Check, LevaConfig]:
    try:
        config = load_config(paths.config_file, home)
    except ConfigError as exc:
        return _failure("config", exc), LevaConfig()
    file = paths.config_file
    detail = str(file) if file.exists() else f"defaults (no {file})"
    return Check("ok", "config", detail), config


def _check_mandoc(mandoc: Path) -> Check:
    if _is_executable(mandoc):
        return Check("ok", "mandoc", str(mandoc))
    return Check("fail", "mandoc", f"not found: {mandoc}", "man pages cannot be read without it")


def _check_pbcopy(pbcopy: Path) -> Check:
    if _is_executable(pbcopy):
        return Check("ok", "pbcopy", str(pbcopy))
    return Check("warn", "pbcopy", f"not found: {pbcopy}", "copying examples will not work")


def _check_manpath(runtime: Runtime, config: LevaConfig, man_dirs: ManDirs) -> Check:
    try:
        dirs = man_dirs(runtime.env, config.extra_man_paths)
    except IngestError as exc:
        return _failure("manpath", exc)
    present = [directory for directory in dirs if directory.is_dir()]
    if not present:
        return Check("fail", "manpath", "no man directory found", "check MANPATH")
    return Check("ok", "manpath", f"{len(dirs)} man dirs, {len(present)} present")


def _check_index(index_db: Path) -> Check:
    if not index_db.exists():
        return Check("warn", "index", f"index missing: {index_db}", "run leva or leva --rebuild")
    try:
        repo = Repository(open_readonly(index_db))
        try:
            stats = repo.stats()
            built_at = repo.meta().get("built_at", "unknown")
        finally:
            repo.close()
    except IndexUnavailableError as exc:
        return _failure("index", exc)
    return Check(
        "ok", "index", f"{stats.entries} entries, {stats.curated} curated, built {built_at}"
    )


def _check_freshness(paths: LevaPaths, runtime: Runtime, config: LevaConfig) -> Check:
    try:
        state = runtime.make_builder(config, runtime.env).staleness(paths.index_db)
    except LevaError as exc:
        return Check("fail", "freshness", f"cannot check: {exc.message}", exc.hint)
    status, detail, hint = _FRESHNESS[state]
    return Check(status, "freshness", detail, hint)


def _online_checks(
    paths: LevaPaths, runtime: Runtime, mandoc: Path, pbcopy: Path, man_dirs: ManDirs
) -> list[Check]:
    config_check, config = _check_config(paths, runtime.home)
    index = _check_index(paths.index_db)
    checks = [
        config_check,
        _check_mandoc(mandoc),
        _check_manpath(runtime, config, man_dirs),
        _check_pbcopy(pbcopy),
        index,
    ]
    if index.status == "ok":
        checks.append(_check_freshness(paths, runtime, config))
    return checks


def collect_checks(
    paths: LevaPaths,
    runtime: Runtime,
    *,
    offline: bool,
    content_root: Path | None = None,
    mandoc: Path = MANDOC,
    pbcopy: Path = PBCOPY,
    man_dirs: ManDirs = default_man_dirs,
    python: tuple[int, int, int] | None = None,
    connect: Callable[[str], sqlite3.Connection] = sqlite3.connect,
) -> list[Check]:
    """Run the checks in their fixed order and return them; failures are checks, not errors.

    The offline set is python, sqlite, content and versions. The online set adds config, mandoc,
    manpath, pbcopy, index and, when the index opens, freshness. Binaries are checked by file
    mode and never run.

    Args:
        paths: Where the config file and the index live.
        runtime: Environment, home and the builder factory.
        offline: Run only the checks that need neither the system man pages nor an index.
        content_root: Root of the bundled content; None uses `default_root()`.
        mandoc: Location of `mandoc`.
        pbcopy: Location of `pbcopy`.
        man_dirs: Returns the man directories from the environment and the extra paths.
        python: Interpreter version; None reads `sys.version_info`.
        connect: Opens an SQLite connection.

    Returns:
        One `Check` per check that ran.
    """
    root = default_root() if content_root is None else content_root
    version = sys.version_info[:3] if python is None else python
    checks = [
        _check_python(version),
        _check_sqlite(connect),
        _check_content(root),
        _check_versions(root),
    ]
    if not offline:
        checks.extend(_online_checks(paths, runtime, mandoc, pbcopy, man_dirs))
    return checks


def run_doctor(paths: LevaPaths, runtime: Runtime, *, offline: bool) -> int:
    """Print one line per check on `runtime.stdout`.

    Returns:
        1 when any check failed, else 0 (warnings do not fail the doctor).
    """
    checks = collect_checks(paths, runtime, offline=offline)
    for check in checks:
        print(format_check(check), file=runtime.stdout)
    return 1 if any(check.status == "fail" for check in checks) else 0
