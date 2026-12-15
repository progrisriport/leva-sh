"""Wire the library, the index builder, the start target and the Textual app from the runtime."""

from __future__ import annotations

from collections.abc import Callable, Mapping, Sequence
from datetime import UTC, datetime
from functools import partial
from pathlib import Path
from typing import TYPE_CHECKING, Final, Protocol, TypeAlias

import leva
from leva.config import LevaConfig, load_config
from leva.content import CuratedYamlProvider, TldrSnapshotProvider, default_root
from leva.ingest import BuildReport, CancelToken, IndexBuilder, ProgressSink, Staleness
from leva.library import Library
from leva.manparse import MandocRenderer
from leva.paths import LevaPaths
from leva.repo import Repository
from leva.search import Searcher
from leva.sources import (
    DEFAULT_BIN_DIRS,
    USER_BIN_DIRS,
    ExecutableScanner,
    ManPageLocator,
    SystemInfo,
    discover_man_dirs,
    run_manpath,
)
from leva.store import open_readonly
from leva.tui import LevaApp, StartTarget

if TYPE_CHECKING:
    from leva.cli._runtime import Runtime

ManDirs: TypeAlias = Callable[[Mapping[str, str], Sequence[Path]], tuple[Path, ...]]

NEEDS_BUILD: Final = frozenset({Staleness.MISSING, Staleness.VERSION_CHANGED})


class Builder(Protocol):
    """Port: what the composition root needs from `leva.ingest.IndexBuilder`."""

    def staleness(self, index_db: Path) -> Staleness:
        """Compare the index at `index_db` with the current state."""
        ...

    def build(
        self, target: Path, progress: ProgressSink, *, cancel: CancelToken | None = None
    ) -> BuildReport:
        """Build the index at `target`, reporting to `progress`; raises `LevaError`."""
        ...


BuilderFactory: TypeAlias = Callable[[LevaConfig, Mapping[str, str]], Builder]


def default_man_dirs(env: Mapping[str, str], extra: Sequence[Path]) -> tuple[Path, ...]:
    """Return the man directories of `manpath` run with `env`, then the fixed ones and `extra`.

    Raises:
        IngestError: `manpath` cannot be run or fails.
    """
    return discover_man_dirs(run_manpath(env), extra)


def now_utc() -> datetime:
    """Return the current time as a timezone-aware UTC datetime."""
    return datetime.now(UTC)


def user_bin_dirs(env: Mapping[str, str]) -> tuple[Path, ...]:
    """Return `USER_BIN_DIRS` under the absolute `HOME` of `env`; none without one."""
    home = Path(env.get("HOME", ""))
    return tuple(home / part for part in USER_BIN_DIRS) if home.is_absolute() else ()


def make_builder(
    config: LevaConfig,
    env: Mapping[str, str],
    *,
    bin_dirs: Sequence[Path] = DEFAULT_BIN_DIRS,
    man_dirs: ManDirs = default_man_dirs,
    system: Callable[[], SystemInfo] = SystemInfo.detect,
    clock: Callable[[], datetime] = now_utc,
    content_root: Path | None = None,
) -> IndexBuilder:
    """Return the builder over this Mac's executables, man pages and the bundled content (D-056).

    Args:
        config: The user's configuration: sections and extra directories.
        env: The user's environment, for `manpath` and `HOME`.
        bin_dirs: Executable directories scanned before the ones of the home folder and
            `config.extra_bin_dirs`.
        man_dirs: Returns the man directories from `env` and `config.extra_man_paths`.
        system: Reads the macOS version, build and architecture.
        clock: Returns the timezone-aware build time.
        content_root: Root of the bundled content; None uses `default_root()`.

    Raises:
        IngestError: `man_dirs` or `system` fails (`manpath`, `sw_vers`).
    """
    root = default_root() if content_root is None else content_root
    return IndexBuilder(
        executables=ExecutableScanner((*bin_dirs, *user_bin_dirs(env), *config.extra_bin_dirs)),
        man=ManPageLocator(man_dirs(env, config.extra_man_paths), config.sections),
        renderer=MandocRenderer(),
        providers=(CuratedYamlProvider(root), TldrSnapshotProvider(root)),
        system=system(),
        config_digest=config.digest(),
        clock=clock,
        leva_version=leva.__version__,
        content_root=root,
    )


def open_library(index_db: Path) -> Library:
    """Open the index read-only and return the library over it.

    Raises:
        IndexUnavailableError: The index is missing, unreadable or has another schema version.
    """
    repo = Repository(open_readonly(index_db))
    return Library(repo, Searcher(repo))


def start_target(query: str) -> StartTarget:
    """Return where the app starts: the search home for a blank query, else the query."""
    text = " ".join(query.split())
    return StartTarget("query", text) if text else StartTarget("search", "")


def configured_builder(paths: LevaPaths, runtime: Runtime) -> Builder:
    """Load `config.toml` and return the builder the runtime makes for it.

    Raises:
        ConfigError: `config.toml` is invalid.
        IngestError: The factory runs `manpath` or `sw_vers` and it fails.
    """
    config = load_config(paths.config_file, runtime.home)
    return runtime.make_builder(config, runtime.env)


def create_app(start: StartTarget, paths: LevaPaths, runtime: Runtime) -> LevaApp:
    """Create the app over the index in `paths`, with the builder the config asks for.

    A missing or outdated index is built inside the app; a changed system only hints at it.
    Nothing is built here.

    Raises:
        ConfigError: `config.toml` is invalid.
        IngestError: `manpath` or `sw_vers` fails.
    """
    builder = configured_builder(paths, runtime)
    state = builder.staleness(paths.index_db)
    return LevaApp(
        partial(open_library, paths.index_db),
        runtime.clipboard,
        builder,
        start,
        paths,
        needs_build=state in NEEDS_BUILD,
        system_changed=state is Staleness.SYSTEM_CHANGED,
    )
