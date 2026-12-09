"""Widgets of the TUI: the shared chrome (header, footer, status line) and the result list."""

from __future__ import annotations

from leva.tui.widgets.footer import FooterBar, format_keys
from leva.tui.widgets.header import TAGLINE, HeaderBox
from leva.tui.widgets.result_list import ResultList, result_prompt, result_tag
from leva.tui.widgets.status import DEFAULT_DURATION, StatusLine, Tone

__all__ = [
    "DEFAULT_DURATION",
    "TAGLINE",
    "FooterBar",
    "HeaderBox",
    "ResultList",
    "StatusLine",
    "Tone",
    "format_keys",
    "result_prompt",
    "result_tag",
]
