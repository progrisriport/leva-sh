"""The built distribution: size, shipped data, nothing that must not ship (T-11.3, NFR-14/15)."""

from __future__ import annotations

import os
import re
import shutil
import subprocess
import tarfile
import zipfile
from pathlib import Path
from typing import Final

import pytest

REPO: Final = Path(__file__).resolve().parents[2]
PACKAGE: Final = REPO / "src" / "leva"
MAX_WHEEL_BYTES: Final = 15 * 1024 * 1024
MAN_PAGE: Final = re.compile(r"/[^/]+\.[1-9ln][^/.]*(\.gz)?$")  # ls.1, git.1.gz, x.1ssl
BUILD_INPUTS: Final = ("pyproject.toml", "README.md", "LICENSE", "LICENSE-CONTENT", "NOTICE.md")


@pytest.fixture(scope="module")
def dist(tmp_path_factory: pytest.TempPathFactory) -> Path:
    """Build the wheel and the sdist of a copy of the sources, offline from the uv cache."""
    uv = shutil.which("uv")
    assert uv is not None, "the project is developed with uv"
    root = tmp_path_factory.mktemp("package")
    for name in BUILD_INPUTS:
        shutil.copy2(REPO / name, root / name)
    shutil.copytree(REPO / "src", root / "src", ignore=shutil.ignore_patterns("__pycache__"))
    result = subprocess.run(
        [uv, "build", "--offline", "--out-dir", str(root / "dist"), str(root)],
        capture_output=True,
        text=True,
        env=dict(os.environ),
        check=False,
    )
    assert result.returncode == 0, result.stderr
    return root / "dist"


@pytest.fixture(scope="module")
def wheel(dist: Path) -> Path:
    (path,) = dist.glob("*.whl")
    return path


@pytest.fixture(scope="module")
def wheel_files(wheel: Path) -> frozenset[str]:
    with zipfile.ZipFile(wheel) as archive:
        return frozenset(archive.namelist())


def source_files(*patterns: str) -> set[str]:
    """Return the wheel paths of the package files matching `patterns`."""
    return {
        f"leva/{path.relative_to(PACKAGE).as_posix()}"
        for pattern in patterns
        for path in PACKAGE.glob(pattern)
    }


def test_wheel_is_pure_python_and_within_the_size_limit(wheel: Path) -> None:
    assert wheel.name.endswith("-py3-none-any.whl")
    assert wheel.stat().st_size <= MAX_WHEEL_BYTES


@pytest.mark.parametrize(
    ("pattern", "minimum"),
    [
        ("content/commands/*.yaml", 150),
        ("content/tldr/*.jsonl", 1),
        ("content/tldr/SOURCE.json", 1),
        ("content/ATTRIBUTION.md", 1),
        ("tui/leva.tcss", 1),
        ("store/**/*.sql", 1),
    ],
)
def test_wheel_ships_every_data_file(
    wheel_files: frozenset[str], pattern: str, minimum: int
) -> None:
    expected = source_files(pattern)
    assert len(expected) >= minimum
    assert expected <= wheel_files


def test_wheel_ships_every_runtime_module_and_not_the_verifier(
    wheel_files: frozenset[str],
) -> None:
    modules = {name for name in source_files("**/*.py") if not name.startswith("leva/verify/")}
    assert modules <= wheel_files
    assert [name for name in wheel_files if name.startswith("leva/verify")] == []


def test_wheel_holds_only_the_package_and_its_metadata(wheel_files: frozenset[str]) -> None:
    roots = {name.split("/")[0] for name in wheel_files}
    assert roots == {"leva", next(root for root in roots if root.endswith(".dist-info"))}
    licenses = {name.rsplit("/", 1)[1] for name in wheel_files if "/licenses/" in name}
    assert licenses == {"LICENSE", "LICENSE-CONTENT", "NOTICE.md"}


@pytest.mark.parametrize(
    ("name", "expected"),
    [("a/ls.1", True), ("a/git.1.gz", True), ("a/x.1ssl.gz", True), ("leva-0.1.0/LICENSE", False)],
)
def test_man_page_pattern(name: str, expected: bool) -> None:
    assert bool(MAN_PAGE.search(name)) is expected


def test_no_man_page_is_distributed(wheel_files: frozenset[str], dist: Path) -> None:
    (sdist,) = dist.glob("*.tar.gz")
    with tarfile.open(sdist) as archive:
        names = wheel_files | set(archive.getnames())
    assert [name for name in names if MAN_PAGE.search(name)] == []


def test_wheel_declares_the_leva_command(wheel: Path) -> None:
    with zipfile.ZipFile(wheel) as archive:
        (entry_points,) = [n for n in archive.namelist() if n.endswith("entry_points.txt")]
        assert "leva = leva.cli:main" in archive.read(entry_points).decode("utf-8")
