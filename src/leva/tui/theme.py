"""Define the Leva palette, Rich styles, Textual theme and stylesheet path.

Colours live only here and in ``leva.tcss`` (D-012, S-1): widgets use the ``STYLE_*``
constants or CSS classes and never write a colour literal.
"""

from __future__ import annotations

from collections.abc import Mapping
from pathlib import Path
from types import MappingProxyType
from typing import Final

from rich.style import Style
from textual.theme import Theme

ACCENT: Final = "#E8B84B"
TEXT: Final = "#D4D4D4"
SECONDARY: Final = "#7A7A7A"
BORDER: Final = "#3A3A3A"
ERROR: Final = "#E85B4B"
SUCCESS: Final = "#4BE87A"

PALETTE: Final[Mapping[str, str]] = MappingProxyType(
    {
        "accent": ACCENT,
        "text": TEXT,
        "secondary": SECONDARY,
        "border": BORDER,
        "error": ERROR,
        "success": SUCCESS,
    }
)

STYLE_TEXT: Final = Style(color=TEXT)
STYLE_SECONDARY: Final = Style(color=SECONDARY)
STYLE_ACCENT: Final = Style(color=ACCENT)
STYLE_SELECTED: Final = Style(color=ACCENT, bold=True)
STYLE_BORDER: Final = Style(color=BORDER)
STYLE_ERROR: Final = Style(color=ERROR)
STYLE_SUCCESS: Final = Style(color=SUCCESS)

# `ansi_default` resets to the terminal's own colour: the background is never painted.
_RESET: Final = "ansi_default"

THEME_NAME: Final = "leva"
THEME: Final = Theme(
    name=THEME_NAME,
    primary=ACCENT,
    secondary=SECONDARY,
    accent=ACCENT,
    warning=ACCENT,
    error=ERROR,
    success=SUCCESS,
    foreground=TEXT,
    background=_RESET,
    surface=_RESET,
    panel=_RESET,
    boost=_RESET,
    dark=True,
    ansi=True,
    variables={
        "ansi-background": _RESET,
        "ansi-foreground": _RESET,
        "block-cursor-foreground": ACCENT,
        "block-cursor-background": _RESET,
        "block-cursor-text-style": "bold",
        "block-cursor-blurred-foreground": TEXT,
        "block-cursor-blurred-background": _RESET,
        "block-cursor-blurred-text-style": "none",
        "block-hover-background": _RESET,
        "border": BORDER,
        "border-blurred": BORDER,
        "input-cursor-background": _RESET,
        "input-cursor-foreground": ACCENT,
        "input-cursor-text-style": "reverse",
        "input-selection-background": BORDER,
        "input-selection-foreground": TEXT,
        "screen-selection-background": BORDER,
        "screen-selection-foreground": TEXT,
        "scrollbar": BORDER,
        "scrollbar-hover": SECONDARY,
        "scrollbar-active": ACCENT,
        "scrollbar-background": _RESET,
        "scrollbar-background-hover": _RESET,
        "scrollbar-background-active": _RESET,
        "scrollbar-corner-color": _RESET,
    },
)

STYLESHEET: Final = Path(__file__).with_name("leva.tcss")
