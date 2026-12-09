"""Shared chrome widgets of the TUI: header box, footer bar and status line."""

from __future__ import annotations

from leva.tui.widgets.footer import FooterBar, format_keys
from leva.tui.widgets.header import TAGLINE, HeaderBox
from leva.tui.widgets.status import DEFAULT_DURATION, StatusLine, Tone

__all__ = [
    "DEFAULT_DURATION",
    "TAGLINE",
    "FooterBar",
    "HeaderBox",
    "StatusLine",
    "Tone",
    "format_keys",
]
