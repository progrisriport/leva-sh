"""Map a file-system location to the `Origin` of the command found there (D-004, D-084)."""

from __future__ import annotations

from pathlib import Path
from typing import Final

from leva.model import Origin

_LOCAL: Final = Path("/usr/local")
_HOMEBREW_PREFIXES: Final = (
    Path("/opt/homebrew"),
    *(_LOCAL / name for name in ("Cellar", "Caskroom", "Homebrew", "opt")),
)
_OTHER_PREFIXES: Final = (_LOCAL, Path("/Users"))


def _under(path: Path, prefixes: tuple[Path, ...]) -> bool:
    return any(path.is_relative_to(prefix) for prefix in prefixes)


def origin_for(path: Path) -> Origin:
    """Return the origin of a path: Homebrew, other (`/usr/local`, a home folder) or macOS.

    Pure: compares path components only, never touching the file system. `/usr/localfoo` and a
    relative path are macOS.
    """
    if _under(path, _HOMEBREW_PREFIXES):
        return Origin.HOMEBREW
    return Origin.OTHER if _under(path, _OTHER_PREFIXES) else Origin.MACOS


def origin_of_file(path: Path) -> Origin:
    """Return the origin of an existing file, following a link out of `/usr/local`.

    Homebrew on Intel Macs links its commands in `/usr/local/bin`, where other installers put
    theirs too: the target of the link tells them apart. A link that cannot be resolved (a
    loop) keeps the origin of its place: it never aborts the build.
    """
    origin = origin_for(path)
    if origin is Origin.OTHER and path.is_relative_to(_LOCAL):
        try:
            target = origin_for(path.resolve())
        except (OSError, RuntimeError):  # Python 3.11 raises RuntimeError on a symlink loop
            return origin
        return Origin.HOMEBREW if target is Origin.HOMEBREW else origin
    return origin
