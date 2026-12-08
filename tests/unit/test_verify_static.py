"""Tests for the static verify mode: `StaticChecker` and its dispatch from `Verifier` (T-7.4)."""

from __future__ import annotations

from collections.abc import Iterator, Mapping
from pathlib import Path

import pytest

from leva.content import ExampleSpec, VerifySpec
from leva.model import Kind, Origin, Section, Subcommand
from leva.repo import Repository
from leva.store import NewEntry, open_readonly
from leva.verify import SANDBOX_PATH, STANDARD_PATH_DIRS, StaticChecker, Verifier
from tests.support.index_factory import FixtureData, FixtureEntry, build_fixture_index


def entry(
    name: str,
    body: str,
    *,
    subcommands: tuple[Subcommand, ...] = (),
) -> FixtureEntry:
    new = NewEntry(
        name=name,
        section="1",
        kind=Kind.EXECUTABLE,
        origin=Origin.MACOS,
        summary=f"{name} tool",
        path=f"/usr/bin/{name}",
        has_man=True,
        curated=False,
        rank=0,
    )
    return FixtureEntry(new, sections=(Section("OPTIONS", body, 0),), subcommands=subcommands)


ENTRIES = (
    entry("ls", "-l -h -S -A -1 --color=when list files"),
    entry("find", "-name -type -exec -print -delete"),
    entry("xargs", "-0 -n number"),
    entry("rm", "-f -r"),
    entry(
        "git",
        "-C <path> run as if started in path",
        subcommands=(
            Subcommand("commit", "record changes", "git-commit", "man"),
            Subcommand("stash", "set changes aside", "git-stash", "man"),
        ),
    ),
    entry("git-commit", "-m message --amend"),
    entry(
        "brew",
        "package manager",
        subcommands=(Subcommand("install", "install a formula", None, "help", "--cask app"),),
    ),
    entry("head", "-n count"),
)


@pytest.fixture(scope="module")
def repo(tmp_path_factory: pytest.TempPathFactory) -> Iterator[Repository]:
    path = tmp_path_factory.mktemp("static") / "index.db"
    build_fixture_index(path, FixtureData(meta={}, entries=ENTRIES))
    repository = Repository(open_readonly(path))
    yield repository
    repository.close()


def make_exe(directory: Path, name: str, *, executable: bool = True) -> None:
    directory.mkdir(parents=True, exist_ok=True)
    target = directory / name
    target.write_text("#!/bin/sh\n", encoding="utf-8")
    target.chmod(0o755 if executable else 0o644)


@pytest.fixture
def bin_dir(tmp_path: Path) -> Path:
    directory = tmp_path / "bin"
    make_exe(directory, "sudo")
    make_exe(directory, "tool")
    make_exe(directory, "plain", executable=False)
    return directory


@pytest.fixture
def checker(repo: Repository) -> StaticChecker:
    return StaticChecker(repo, path_dirs=())


def test_standard_path_dirs_follow_the_sandbox_path() -> None:
    assert tuple(Path(part) for part in SANDBOX_PATH.split(":")) == STANDARD_PATH_DIRS


@pytest.mark.parametrize(
    "cmd",
    [
        "ls -l d",
        "ls -lhS d",
        "ls --color=auto d",
        "ls -l {{dir}}",
        "ls -- -l",
        "head -5 f",
        "find . -name x -type f",
        "find . -name x -exec rm -f {} +",
        "find . -exec rm {} \\; -print",
        "ls -l | xargs -0 rm -f",
        "git commit -m msg",
        "git -C repo commit --amend",
        "brew install --cask app",
        "A=1 ls -l > out 2>&1",
        "ls",
    ],
)
def test_check_accepts_documented_commands(checker: StaticChecker, cmd: str) -> None:
    assert checker.check(cmd) is None


@pytest.mark.parametrize(
    ("cmd", "detail"),
    [
        ("ls -Z d", "undocumented flag for ls: -Z"),
        ("ls -lZ d", "undocumented flag for ls: -Z"),
        ("ls --nope", "undocumented flag for ls: --nope"),
        ("ls --nope=1", "undocumented flag for ls: --nope"),
        ("find . -name x -exec rm -Z {} +", "undocumented flag for rm: -Z"),
        ("find . -exec rm {} \\; -Z", "undocumented flag for find: -Z"),
        ("ls -l | xargs -Z rm", "undocumented flag for xargs: -Z"),
        ("git commit --bogus", "undocumented flag for git: --bogus"),
        ("brew install --nope app", "undocumented flag for brew: --nope"),
        ("frob", "unknown program: frob"),
        ("ls -l; frob -x", "unknown program: frob"),
        ("ls 'x", "cannot split command"),
    ],
)
def test_check_reports_the_first_failure(checker: StaticChecker, cmd: str, detail: str) -> None:
    assert checker.check(cmd) == detail


def test_subcommand_flags_are_cached_and_a_missing_page_adds_nothing(
    checker: StaticChecker,
) -> None:
    assert checker.check("git commit -m a") is None
    assert checker.check("git commit --amend") is None
    assert checker.check("git stash -m a") == "undocumented flag for git: -m"


def test_check_rejects_a_continuation_without_a_find(checker: StaticChecker) -> None:
    assert checker.check("-print") == "unknown program: -print"


def test_check_ignores_a_find_clause_inside_the_continuation_lookup(
    checker: StaticChecker,
) -> None:
    # The previous argv is the inner `rm`; the continuation still belongs to the earlier `find`.
    assert checker.check("find . -exec rm {} \\; -delete") is None


def test_sudo_is_unknown_unless_indexed_or_on_the_path(
    repo: Repository, bin_dir: Path, checker: StaticChecker
) -> None:
    assert checker.check("sudo ls -l") == "unknown program: sudo"
    assert StaticChecker(repo, path_dirs=(bin_dir,)).check("sudo ls -l") is None


def test_program_only_on_the_path_has_no_documentation(repo: Repository, bin_dir: Path) -> None:
    checker = StaticChecker(repo, path_dirs=(bin_dir,))

    assert checker.check("tool") is None
    assert checker.check("tool -x") == "no documentation for tool"


def test_non_executable_file_is_not_a_program(repo: Repository, bin_dir: Path) -> None:
    checker = StaticChecker(repo, path_dirs=(bin_dir,))

    assert checker.check("plain") == "unknown program: plain"


def test_text_of_a_program_is_read_once(repo: Repository) -> None:
    class Counting:
        def __init__(self) -> None:
            self.calls = 0

        def __getattr__(self, name: str) -> object:
            return getattr(repo, name)

        def sections(self, entry_id: int) -> list[Section]:
            self.calls += 1
            return repo.sections(entry_id)

    counting = Counting()
    checker = StaticChecker(counting, path_dirs=())  # type: ignore[arg-type]  # duck-typed wrapper

    assert checker.check("ls -l a") is None
    assert checker.check("ls -h b") is None
    assert counting.calls == 1


@pytest.fixture
def verifier(repo: Repository, tmp_path: Path) -> Verifier:
    return Verifier(repo, workdir=tmp_path / "work", macos="15.1")


def static_spec(
    cmd: str, *, mapping: Mapping[str, str] | None = None, min_macos: str | None = None
) -> ExampleSpec:
    verify = VerifySpec(mode="static", bind=mapping or {}, min_macos=min_macos)
    return ExampleSpec("demo-static", "Demo", cmd, verify)


def test_verifier_passes_a_documented_static_example(verifier: Verifier) -> None:
    result = verifier.verify("ls", static_spec("ls -l"))

    assert (result.example_id, result.status, result.detail) == ("demo-static", "pass", "ok")


def test_verifier_fails_an_undocumented_static_example(verifier: Verifier) -> None:
    result = verifier.verify("ls", static_spec("ls -Z"))

    assert (result.status, result.detail) == ("fail", "undocumented flag for ls: -Z")


def test_verifier_static_without_an_index_is_a_programmer_error(tmp_path: Path) -> None:
    verifier = Verifier(None, workdir=tmp_path, macos="15.1")

    with pytest.raises(ValueError, match=r"^static mode needs an index$"):
        verifier.verify("ls", static_spec("ls"))


def test_verifier_checks_min_macos_before_static(tmp_path: Path) -> None:
    verifier = Verifier(None, workdir=tmp_path, macos="15.1")

    result = verifier.verify("ls", static_spec("ls", min_macos="99"))

    assert (result.status, result.detail) == ("skip", "needs macOS 99")
