"""README.md keeps up with the command line, the key bindings and the curated content (T-11.5)."""

from __future__ import annotations

import io
import re
from pathlib import Path
from typing import Final

import pytest
from textual.binding import Binding

from leva.cli._args import parse_args
from leva.content import CuratedYamlProvider, default_root
from leva.tui import LevaApp
from leva.tui.screens import CardScreen, SearchScreen
from leva.tui.widgets import CardView, ManualView, ResultList

README: Final = (Path(__file__).resolve().parents[2] / "README.md").read_text(encoding="utf-8")
KEY_NAMES: Final = {
    "slash": "/",
    "question_mark": "?",
    "left_square_bracket": "[",
    "right_square_bracket": "]",
    "pageup": "PgUp",
    "pagedown": "PgDn",
    "escape": "Esc",
    "up": "↑",
    "down": "↓",
    "left": "←",
    "right": "→",
    "enter": "Enter",
    "space": None,  # a second key of "page down" in the manual
}


def test_every_option_is_documented() -> None:
    stdout = io.StringIO()
    assert parse_args(["--help"], stdout=stdout, stderr=io.StringIO()) == 0
    options = set(re.findall(r"--[a-z]+", stdout.getvalue()))
    assert options >= {"--about", "--version", "--rebuild", "--help", "--offline"}
    assert {option for option in options if f"{option}" not in README} == set()


def readme_key(key: str) -> str | None:
    """Return `key` as the README writes it, or None when it is left out on purpose."""
    *modifiers, name = key.split("+")
    if not modifiers and name in KEY_NAMES:
        return KEY_NAMES[name]
    shown = KEY_NAMES.get(name) or (name.upper() if "ctrl" in modifiers else name)
    shown = shown if len(shown) == 1 else shown.capitalize() if shown.islower() else shown
    return "+".join([*(modifier.capitalize() for modifier in modifiers), shown])


@pytest.mark.parametrize(
    "owner", [LevaApp, SearchScreen, CardScreen, CardView, ManualView, ResultList]
)
def test_every_key_is_documented(owner: type) -> None:
    keys = [
        key
        for binding in vars(owner)["BINDINGS"]
        if isinstance(binding, Binding)
        for key in binding.key.split(",")
    ]
    assert keys
    table = README[README.index("| Key | Action |") : README.index("### Configuration")]
    documented = set(re.findall(r"`([^`]+)`", table)) | set("12345")
    wanted = {shown for key in keys if (shown := readme_key(key)) is not None}
    assert wanted - documented == set()


def test_the_number_of_curated_commands_is_current() -> None:
    count = sum(1 for _ in CuratedYamlProvider(default_root()).load())
    assert f"- {count} curated commands with " in README
