"""Palette, theme and stylesheet rules of the TUI (CLAUDE.md "TUI rules", D-012, S-1)."""

from __future__ import annotations

import re
from pathlib import Path

import pytest
from rich.style import Style
from textual.app import App, ComposeResult
from textual.color import Color
from textual.containers import Vertical
from textual.widgets import Input, OptionList, TabbedContent, TabPane

from leva.tui import theme

PALETTE_ROLES = {"accent", "text", "secondary", "border", "error", "success"}
PALETTE_HEX = {
    "accent": "#E8B84B",
    "text": "#D4D4D4",
    "secondary": "#7A7A7A",
    "border": "#3A3A3A",
    "error": "#E85B4B",
    "success": "#4BE87A",
}
HEX_RE = re.compile(r"#[0-9A-Fa-f]{3,8}\b")
DECLARATION_RE = re.compile(r"([a-z-]+)\s*:\s*([^;{}]+);")
COMMENT_RE = re.compile(r"/\*.*?\*/", re.DOTALL)
FORBIDDEN_BORDERS = {
    "tall",
    "wide",
    "outer",
    "round",
    "heavy",
    "double",
    "ascii",
    "panel",
    "inner",
    "hkey",
    "vkey",
    "thick",
    "blank",
    "dashed",
}
ALLOWED_COLOUR_TOKENS = {
    *PALETTE_HEX.values(),
    "ansi_default",
    "transparent",
    "solid",
    "none",
    "bold",
    "reverse",
}
S1_VARIABLES = {
    "ansi-background",
    "ansi-foreground",
    "block-cursor-foreground",
    "block-cursor-background",
    "block-cursor-text-style",
    "block-cursor-blurred-foreground",
    "block-cursor-blurred-background",
    "block-cursor-blurred-text-style",
    "block-hover-background",
    "border",
    "border-blurred",
    "input-cursor-background",
    "input-cursor-foreground",
    "input-cursor-text-style",
    "input-selection-background",
    "input-selection-foreground",
    "screen-selection-background",
    "screen-selection-foreground",
    "scrollbar",
    "scrollbar-hover",
    "scrollbar-active",
    "scrollbar-background",
    "scrollbar-background-hover",
    "scrollbar-background-active",
    "scrollbar-corner-color",
}
ALLOWED_VARIABLE_VALUES = {*PALETTE_HEX.values(), "ansi_default", "bold", "none", "reverse"}


def _tcss_declarations() -> list[tuple[str, str]]:
    """Return the (property, value) pairs of leva.tcss, comments stripped."""
    text = COMMENT_RE.sub("", theme.STYLESHEET.read_text(encoding="utf-8"))
    return [(name, value.strip()) for name, value in DECLARATION_RE.findall(text)]


def _is_colour_property(name: str) -> bool:
    if name.startswith("scrollbar-size"):
        return False
    return (
        name.endswith("color") or name == "background" or name.startswith(("border", "scrollbar"))
    )


def _tokens(value: str) -> list[str]:
    return value.split()


def _is_allowed_token(token: str) -> bool:
    if token.upper() in ALLOWED_COLOUR_TOKENS or token in ALLOWED_COLOUR_TOKENS:
        return True
    return re.fullmatch(r"\d+(\.\d+)?%", token) is not None


# --- palette -----------------------------------------------------------------


def test_palette_has_the_six_roles_with_the_design_system_hex() -> None:
    assert set(theme.PALETTE) == PALETTE_ROLES
    assert dict(theme.PALETTE) == PALETTE_HEX


def test_palette_is_read_only() -> None:
    with pytest.raises(TypeError):
        theme.PALETTE["accent"] = "#000000"  # type: ignore[index]  # proves the mapping is read-only


def test_every_hex_in_the_stylesheet_is_a_palette_colour() -> None:
    text = COMMENT_RE.sub("", theme.STYLESHEET.read_text(encoding="utf-8"))
    literals = {m.upper() for m in HEX_RE.findall(text)}
    assert literals
    assert literals <= set(PALETTE_HEX.values())


def test_every_hex_in_theme_source_is_a_palette_colour() -> None:
    source = Path(theme.__file__).read_text(encoding="utf-8")
    literals = {m.upper() for m in HEX_RE.findall(source)}
    assert literals == set(PALETTE_HEX.values())


def test_colour_properties_use_only_palette_and_reset_tokens() -> None:
    offenders = [
        (name, value)
        for name, value in _tcss_declarations()
        if _is_colour_property(name) and not all(_is_allowed_token(t) for t in _tokens(value))
    ]
    assert offenders == []


def test_colour_check_rejects_named_colours() -> None:
    for token in ("red", "ansi_red", "white", "$accent", "#1A1A1A"):
        assert not _is_allowed_token(token)


def test_background_is_always_the_terminal_reset() -> None:
    values = [value for name, value in _tcss_declarations() if name == "background"]
    assert values
    assert set(values) == {"ansi_default"}


def test_no_forbidden_border_keyword_in_the_stylesheet() -> None:
    offenders = [
        (name, value)
        for name, value in _tcss_declarations()
        if name.startswith("border") and FORBIDDEN_BORDERS & set(_tokens(value))
    ]
    assert offenders == []


# --- theme -------------------------------------------------------------------


def test_theme_identity_and_surfaces_are_transparent() -> None:
    t = theme.THEME
    assert t.name == theme.THEME_NAME == "leva"
    assert t.ansi is True
    assert t.dark is True
    assert t.background == t.surface == t.panel == t.boost == "ansi_default"


def test_theme_colours_come_from_the_palette() -> None:
    t = theme.THEME
    assert t.primary == t.accent == t.warning == theme.ACCENT
    assert t.secondary == theme.SECONDARY
    assert t.error == theme.ERROR
    assert t.success == theme.SUCCESS
    assert t.foreground == theme.TEXT


def test_theme_defines_every_s1_variable_with_an_allowed_value() -> None:
    variables = theme.THEME.variables
    assert set(variables) >= S1_VARIABLES
    assert set(variables.values()) <= ALLOWED_VARIABLE_VALUES
    assert variables["ansi-background"] == "ansi_default"
    assert variables["ansi-foreground"] == "ansi_default"
    assert variables["block-cursor-background"] == "ansi_default"


# --- Rich styles -------------------------------------------------------------


def test_selected_style_is_bold_accent() -> None:
    assert theme.STYLE_SELECTED.color is not None
    assert theme.STYLE_SELECTED.color.name == theme.ACCENT.lower()
    assert theme.STYLE_SELECTED.bold is True


def test_only_the_selected_style_is_bold() -> None:
    plain = (
        theme.STYLE_TEXT,
        theme.STYLE_SECONDARY,
        theme.STYLE_ACCENT,
        theme.STYLE_BORDER,
        theme.STYLE_ERROR,
        theme.STYLE_SUCCESS,
    )
    assert all(not style.bold for style in plain)


def test_styles_never_set_a_background() -> None:
    styles: tuple[Style, ...] = (
        theme.STYLE_TEXT,
        theme.STYLE_SECONDARY,
        theme.STYLE_ACCENT,
        theme.STYLE_SELECTED,
        theme.STYLE_BORDER,
        theme.STYLE_ERROR,
        theme.STYLE_SUCCESS,
    )
    assert all(style.bgcolor is None for style in styles)


def test_styles_use_their_palette_colour() -> None:
    expected = {
        theme.STYLE_TEXT: theme.TEXT,
        theme.STYLE_SECONDARY: theme.SECONDARY,
        theme.STYLE_ACCENT: theme.ACCENT,
        theme.STYLE_BORDER: theme.BORDER,
        theme.STYLE_ERROR: theme.ERROR,
        theme.STYLE_SUCCESS: theme.SUCCESS,
    }
    for style, hex_value in expected.items():
        assert style.color is not None
        assert style.color.name == hex_value.lower()


# --- stylesheet file ---------------------------------------------------------


def test_stylesheet_ships_inside_the_package() -> None:
    assert theme.STYLESHEET.is_file()
    assert theme.STYLESHEET.name == "leva.tcss"
    assert theme.STYLESHEET.parent == Path(theme.__file__).parent


# --- Textual smoke test ------------------------------------------------------


class _ThemeApp(App[None]):
    CSS_PATH = theme.STYLESHEET

    def __init__(self) -> None:
        super().__init__()
        self.register_theme(theme.THEME)
        self.theme = theme.THEME_NAME

    def compose(self) -> ComposeResult:
        box = Vertical(classes="box")
        box.border_title = "Box"
        with box:
            yield Input(placeholder="search", id="search")
            yield OptionList("one", "two", "three")
            with TabbedContent():
                with TabPane("First"):
                    yield Input(id="inner")
                with TabPane("Second"):
                    yield Input(id="other")


async def test_theme_and_stylesheet_apply_in_a_textual_app() -> None:
    app = _ThemeApp()
    async with app.run_test(size=(80, 24)) as pilot:
        await pilot.pause()
        assert app.theme == "leva"

        box = app.query_one(".box", Vertical)
        assert box.styles.border_top[0] == "solid"
        assert box.styles.border_top[1] == Color.parse(theme.BORDER)

        search = app.query_one("#search", Input)
        app.query_one(OptionList).focus()
        await pilot.pause()
        assert search.styles.border_top[0] == "solid"
        assert search.styles.border_top[1] == Color.parse(theme.BORDER)

        search.focus()
        await pilot.pause()
        assert search.styles.border_top[0] == "solid"
        assert search.styles.border_top[1] == Color.parse(theme.ACCENT)

        option_list = app.query_one(OptionList)
        option_list.highlighted = 0
        await pilot.pause()
        highlighted = option_list.get_component_rich_style("option-list--option-highlighted")
        assert highlighted.color is not None
        assert highlighted.color.get_truecolor().hex.upper() == theme.ACCENT
        assert highlighted.bold is True
