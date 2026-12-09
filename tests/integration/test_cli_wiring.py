"""`leva.cli` over the real `IndexBuilder` and mandoc: headless rebuild and the launch staleness."""

from __future__ import annotations

import fcntl
import shutil
from collections.abc import Iterator, Mapping, Sequence
from contextlib import contextmanager
from dataclasses import dataclass, replace
from functools import partial
from pathlib import Path

import pytest

from leva.cli import main, make_builder
from leva.cli._wiring import BuilderFactory
from leva.ingest import BUSY
from leva.ingest._lock import LOCK_NAME
from leva.repo import Repository
from leva.sources import SystemInfo
from leva.store import open_readonly
from tests.support.cli import CliHarness, cli_harness
from tests.support.fake_bin import fake_bin

FIXTURES = Path(__file__).resolve().parents[1] / "fixtures"
SYSTEM = SystemInfo("26.2", "25C56", "arm64")

pytestmark = pytest.mark.skipif(not Path("/usr/bin/mandoc").exists(), reason="mandoc not installed")


@dataclass(frozen=True)
class Tree:
    """A synthetic bin directory and the builder factory that scans only it and its man tree."""

    bin: Path
    factory: BuilderFactory


@pytest.fixture
def tree(tmp_path: Path) -> Tree:
    man_dir = tmp_path / "tree" / "man"
    man1 = man_dir / "man1"
    man1.mkdir(parents=True)
    for page in (FIXTURES / "man" / "src").glob("*.1"):
        shutil.copy(page, man1 / page.name)
    bin_dir = tmp_path / "tree" / "bin"
    fake_bin(bin_dir, "leva-sample", "exit 0")
    fake_bin(bin_dir, "leva-other", "exit 0")

    def man_dirs(_env: Mapping[str, str], _extra: Sequence[Path]) -> tuple[Path, ...]:
        return (man_dir,)

    factory: BuilderFactory = partial(
        make_builder,
        bin_dirs=(bin_dir,),
        man_dirs=man_dirs,
        system=lambda: SYSTEM,
        content_root=FIXTURES / "content" / "valid",
    )
    return Tree(bin_dir, factory)


def wired(tree: Tree, *, interactive: bool = False) -> CliHarness:
    """A harness whose runtime builds with the real builder over `tree`."""
    h = cli_harness(interactive=interactive)
    return replace(h, runtime=replace(h.runtime, make_builder=tree.factory))


def launched_flags(tree: Tree) -> tuple[bool, bool]:
    """Run the TUI launch against the real builder; return the app's staleness flags."""
    h = wired(tree, interactive=True)

    assert main(["leva-sample"], runtime=h.runtime) == 0

    (app,) = h.apps
    # no public accessor: the app only acts on these inside `run`, which the harness skips
    return app._needs_build, app._system_changed


def test_rebuild_writes_a_usable_index(tree: Tree, tmp_path: Path) -> None:
    h = wired(tree)

    assert main(["--rebuild"], runtime=h.runtime) == 0

    repo = Repository(open_readonly(tmp_path / "index.db"))
    try:
        assert repo.get_entry("leva-sample") is not None
    finally:
        repo.close()
    err = h.stderr.getvalue()
    assert err.startswith("scan...\n")
    assert "render (" in err
    assert f"built {tmp_path / 'index.db'}: " in err
    assert h.stdout.getvalue() == ""


def test_launch_staleness_follows_the_real_index(tree: Tree, tmp_path: Path) -> None:
    assert launched_flags(tree) == (True, False)  # no index yet

    assert main(["--rebuild"], runtime=wired(tree).runtime) == 0
    assert launched_flags(tree) == (False, False)  # fresh

    fake_bin(tree.bin, "leva-third", "exit 0")
    assert launched_flags(tree) == (False, True)  # an executable appeared

    (tmp_path / "index.db").unlink()
    assert launched_flags(tree) == (True, False)  # missing again


@contextmanager
def held_lock(path: Path) -> Iterator[None]:
    with path.open("w") as handle:
        fcntl.flock(handle.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
        try:
            yield
        finally:
            fcntl.flock(handle.fileno(), fcntl.LOCK_UN)


def test_rebuild_with_a_busy_lock_keeps_the_existing_index(tree: Tree, tmp_path: Path) -> None:
    assert main(["--rebuild"], runtime=wired(tree).runtime) == 0
    before = (tmp_path / "index.db").read_bytes()
    h = wired(tree)

    with held_lock(tmp_path / LOCK_NAME):
        assert main(["--rebuild"], runtime=h.runtime) == 1

    err = h.stderr.getvalue()
    assert f"error: {BUSY}\n" in err
    assert "hint: wait for it to finish, then try again\n" in err
    assert (tmp_path / "index.db").read_bytes() == before
