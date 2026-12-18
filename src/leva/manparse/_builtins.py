"""Turn the SHELL BUILTIN COMMANDS section of a parsed shell man page into builtin docs."""

from __future__ import annotations

import re
from dataclasses import dataclass

from leva.manparse._definitions import DefinitionItem, definition_items
from leva.manparse._name import MAX_SUMMARY, first_sentence
from leva.manparse._sections import ParsedMan
from leva.model import is_name

_NAME = re.compile(r"[a-z][a-z0-9_-]*")
_SYMBOL_NAMES = frozenset({".", ":", "[", "-"})
_PROSE = re.compile(r"[`']|[A-Za-z)][.;,]$")


@dataclass(frozen=True, slots=True)
class BuiltinDoc:
    """The documentation of one shell builtin.

    Attributes:
        name: The builtin's name; non-empty, no whitespace.
        synopsis: The item's term lines whose first token is `name`, joined with newlines.
        summary: One line of at most 200 characters.
        body: The item's description.

    Raises:
        ValueError: If `name` is empty or has whitespace, or `summary` is longer than 200
            characters or has a line break.
    """

    name: str
    synopsis: str
    summary: str
    body: str

    def __post_init__(self) -> None:
        if not is_name(self.name):
            raise ValueError(f"BuiltinDoc.name must be non-empty without whitespace: {self.name!r}")
        has_break = "".join(self.summary.splitlines()) != self.summary
        if len(self.summary) > MAX_SUMMARY or has_break:
            raise ValueError(f"BuiltinDoc.summary must be one line of <= {MAX_SUMMARY} chars")


def extract_builtins(
    parsed: ParsedMan, heading: str = "SHELL BUILTIN COMMANDS"
) -> list[BuiltinDoc]:
    """Extract the builtins documented in the sections titled `heading` (D-043).

    Every section whose heading equals `heading` exactly is read as a definition list. Items
    without a description (an introductory paragraph, stray prose) are skipped, and so are term
    lines that are wrapped prose or the continuation of a wrapped synopsis. Each distinct first
    token that is shaped like a builtin name becomes one builtin; the first item that documents
    a name wins. Never raises.

    Pre: `parsed` comes from `parse_man`.
    Post: unique names, sorted in plain `str` order; empty when no section matches.

    Args:
        parsed: A parsed zshbuiltins(1) or bash(1) page.
        heading: The section heading to read.

    Returns:
        The builtin docs sorted by name.
    """
    found: dict[str, BuiltinDoc] = {}
    for section in parsed.sections:
        if section.heading != heading:
            continue
        for item in definition_items(section.body):
            for doc in _docs(item):
                found.setdefault(doc.name, doc)
    return [found[name] for name in sorted(found)]


def _docs(item: DefinitionItem) -> list[BuiltinDoc]:
    """Return one doc per distinct builtin name among `item`'s terms; none without a description."""
    if not item.description.strip():
        return []
    terms = _synopsis_terms(item.terms)
    summary = first_sentence(item.description)
    names = dict.fromkeys(name for term in terms if (name := _name_of(term)))
    return [
        BuiltinDoc(
            name=name,
            synopsis="\n".join(term for term in terms if term.split()[0] == name),
            summary=summary,
            body=item.description,
        )
        for name in names
    ]


def _synopsis_terms(terms: tuple[str, ...]) -> list[str]:
    """Drop the term lines that are wrapped prose or the continuation of a wrapped synopsis."""
    prose = [_PROSE.search(term) is not None for term in terms]
    kept: list[str] = []
    depth = 0
    for index, term in enumerate(terms):
        wrapped = depth > 0
        depth = max(0, depth + term.count("[") - term.count("]"))
        followed_by_prose = index + 1 < len(terms) and prose[index + 1]
        if not (wrapped or prose[index] or followed_by_prose):
            kept.append(term)
    return kept


def _name_of(term: str) -> str | None:
    """Return the builtin name that starts `term`, or None when it is an argument or a word."""
    tokens = term.split()
    name = tokens[0]
    if name not in _SYMBOL_NAMES and not _NAME.fullmatch(name):
        return None
    if len(tokens) > 1 and tokens[1].startswith("..."):
        return None
    return name
