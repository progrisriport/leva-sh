"""Widgets of the TUI: the shared chrome, the result list and the card view."""

from __future__ import annotations

from leva.tui.widgets.card_view import (
    CRUMB_SEPARATOR,
    NO_CURATED_CARD,
    NO_SUMMARY,
    NOTE_LABELS,
    NOTE_ORDER,
    TAB_IDS,
    TAB_TITLES,
    CardView,
    Crumb,
    crumb_labels,
    facts_line,
    is_own_card,
)
from leva.tui.widgets.footer import FooterBar, format_keys
from leva.tui.widgets.header import TAGLINE, HeaderBox
from leva.tui.widgets.result_list import ResultList, result_prompt, result_tag
from leva.tui.widgets.status import DEFAULT_DURATION, StatusLine, Tone

__all__ = [
    "CRUMB_SEPARATOR",
    "DEFAULT_DURATION",
    "NOTE_LABELS",
    "NOTE_ORDER",
    "NO_CURATED_CARD",
    "NO_SUMMARY",
    "TAB_IDS",
    "TAB_TITLES",
    "TAGLINE",
    "CardView",
    "Crumb",
    "FooterBar",
    "HeaderBox",
    "ResultList",
    "StatusLine",
    "Tone",
    "crumb_labels",
    "facts_line",
    "format_keys",
    "is_own_card",
    "result_prompt",
    "result_tag",
]
