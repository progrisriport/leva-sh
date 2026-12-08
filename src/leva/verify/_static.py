"""Static verification: programs exist and every flag is documented in the index (T-7.4, D-060)."""

from __future__ import annotations

import os
import re
from collections.abc import Iterable, Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Final

from leva.content import Argv, own_arguments, simple_commands
from leva.model import Entry, Subcommand
from leva.repo import Repository
from leva.verify._sandbox import SANDBOX_PATH

STANDARD_PATH_DIRS: Final[tuple[Path, ...]] = tuple(Path(part) for part in SANDBOX_PATH.split(":"))

_FLAG: Final = re.compile(r"(?<![A-Za-z0-9_-])-{1,2}[A-Za-z0-9@%?#+][A-Za-z0-9_.+-]*")
_NUMBER: Final = re.compile(r"-[0-9]+")
_END_OF_OPTIONS: Final = "--"
_FIND: Final = "find"


def _documented_flags(texts: Iterable[str]) -> frozenset[str]:
    return frozenset(match.group().rstrip(".") for text in texts for match in _FLAG.finditer(text))


def _options(words: Argv) -> list[str]:
    """Return the words that are options: before ``--``, starting with ``-``, not ``-`` itself."""
    options: list[str] = []
    for word in words:
        if word == _END_OF_OPTIONS:
            break
        if word.startswith("-") and word != "-":
            options.append(word)
    return options


def _missing_flag(option: str, documented: frozenset[str]) -> str | None:
    """Return the first flag of `option` that is not in `documented`, or ``None``."""
    if option.startswith("--"):
        flag = option.split("=", 1)[0]
        return None if flag in documented else flag
    if option in documented or _NUMBER.fullmatch(option):
        return None
    if len(option) == 2:
        return option
    return next((f"-{letter}" for letter in option[1:] if f"-{letter}" not in documented), None)


@dataclass(frozen=True, slots=True)
class _ProgramDoc:
    """What the index knows about one program: its own flags and its subcommands."""

    flags: frozenset[str]
    subcommands: dict[str, Subcommand]


class StaticChecker:
    """Check a command text against the index without running it (DITS §16, D-060).

    Every program must be an index entry or an executable file in `path_dirs`; every option
    must appear in the man or help text of the entry (and of the subcommand page for
    ``git commit``-style commands). Flag sets are cached per program and subcommand.
    """

    def __init__(self, repo: Repository, *, path_dirs: Sequence[Path] = STANDARD_PATH_DIRS) -> None:
        """Keep the index and the directories searched for programs; nothing is read yet."""
        self._repo = repo
        self._path_dirs = tuple(path_dirs)
        self._docs: dict[int, _ProgramDoc] = {}
        self._subcommand_flags: dict[tuple[int, str], frozenset[str]] = {}

    def check(self, cmd: str) -> str | None:
        """Check every simple command of `cmd`.

        Args:
            cmd: Example command, possibly with ``{{placeholders}}``.

        Returns:
            ``None`` when everything is known and documented, else the detail of the first
            failure: ``cannot split command``, ``unknown program: <p>``,
            ``no documentation for <p>`` or ``undocumented flag for <p>: <flag>``.
        """
        try:
            argvs = simple_commands(cmd)
        except ValueError:
            return "cannot split command"
        seen_find = False
        for argv in argvs:
            detail = self._check_argv(argv, seen_find)
            if detail is not None:
                return detail
            seen_find = seen_find or argv[0] == _FIND
        return None

    def _check_argv(self, argv: Argv, seen_find: bool) -> str | None:
        if argv[0].startswith("-"):
            # The rest of a `find` after an escaped `;`: its flags belong to `find`.
            if not seen_find:
                return f"unknown program: {argv[0]}"
            program = _FIND
        else:
            program = argv[0]
        entry = self._repo.get_entry(program)
        if entry is None and not self._on_path(program):
            return f"unknown program: {program}"
        return self._check_options(program, entry, own_arguments(argv))

    def _on_path(self, program: str) -> bool:
        return any(
            (directory / program).is_file() and os.access(directory / program, os.X_OK)
            for directory in self._path_dirs
        )

    def _check_options(self, program: str, entry: Entry | None, own: Argv) -> str | None:
        options = _options(own)
        if not options:
            return None
        if entry is None:
            return f"no documentation for {program}"
        documented = self._flags(entry, own)
        for option in options:
            missing = _missing_flag(option, documented)
            if missing is not None:
                return f"undocumented flag for {program}: {missing}"
        return None

    def _flags(self, entry: Entry, own: Argv) -> frozenset[str]:
        doc = self._doc(entry)
        name = next(
            (arg for arg in own if not arg.startswith("-") and arg in doc.subcommands), None
        )
        if name is None:
            return doc.flags
        key = (entry.id, name)
        if key not in self._subcommand_flags:
            self._subcommand_flags[key] = doc.flags | self._page_flags(doc.subcommands[name])
        return self._subcommand_flags[key]

    def _doc(self, entry: Entry) -> _ProgramDoc:
        if entry.id not in self._docs:
            subcommands = self._repo.subcommands(entry.id)
            texts = [section.body for section in self._repo.sections(entry.id)]
            for subcommand in subcommands:
                texts.extend((subcommand.summary, subcommand.body))
            self._docs[entry.id] = _ProgramDoc(
                _documented_flags(texts), {sub.name: sub for sub in subcommands}
            )
        return self._docs[entry.id]

    def _page_flags(self, subcommand: Subcommand) -> frozenset[str]:
        """Return the flags of the page of `subcommand` (``git-commit``), empty when it has none."""
        if subcommand.entry_name is None:
            return frozenset()
        page = self._repo.get_entry(subcommand.entry_name)
        if page is None:
            return frozenset()
        return _documented_flags(section.body for section in self._repo.sections(page.id))
