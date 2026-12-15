"""Widgets of the TUI: the shared chrome, the result list and the card view."""

from __future__ import annotations

from leva.tui.widgets.card_view import (
    CRUMB_SEPARATOR,
    NO_CURATED_CARD,
    NO_EXAMPLES,
    NO_RELATED,
    NO_SUBCOMMANDS,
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
from leva.tui.widgets.example_list import (
    TLDR_LABEL,
    ExampleList,
    OverviewExampleList,
    example_prompt,
)
from leva.tui.widgets.footer import FooterBar, fit_keys, format_keys
from leva.tui.widgets.header import TAGLINE, HeaderBox
from leva.tui.widgets.manual_view import NO_MANUAL, ManualView, manual_lines
from leva.tui.widgets.related_list import RelatedList, no_entry_message
from leva.tui.widgets.result_list import ResultList, result_prompt, result_tag
from leva.tui.widgets.status import DEFAULT_DURATION, StatusLine, Tone
from leva.tui.widgets.subcommand_list import (
    SUBCOMMAND_NOT_FOUND,
    SubcommandList,
    subcommand_prompt,
)

__all__ = [
    "CRUMB_SEPARATOR",
    "DEFAULT_DURATION",
    "NOTE_LABELS",
    "NOTE_ORDER",
    "NO_CURATED_CARD",
    "NO_EXAMPLES",
    "NO_MANUAL",
    "NO_RELATED",
    "NO_SUBCOMMANDS",
    "NO_SUMMARY",
    "SUBCOMMAND_NOT_FOUND",
    "TAB_IDS",
    "TAB_TITLES",
    "TAGLINE",
    "TLDR_LABEL",
    "CardView",
    "Crumb",
    "ExampleList",
    "FooterBar",
    "HeaderBox",
    "ManualView",
    "OverviewExampleList",
    "RelatedList",
    "ResultList",
    "StatusLine",
    "SubcommandList",
    "Tone",
    "crumb_labels",
    "example_prompt",
    "facts_line",
    "fit_keys",
    "format_keys",
    "is_own_card",
    "manual_lines",
    "no_entry_message",
    "result_prompt",
    "result_tag",
    "subcommand_prompt",
]
