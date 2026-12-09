"""Screens of the TUI; every screen subclasses `LevaScreen`."""

from __future__ import annotations

from leva.tui.screens.about import AboutScreen
from leva.tui.screens.base import LevaScreen
from leva.tui.screens.card import CardScreen
from leva.tui.screens.error import ErrorScreen
from leva.tui.screens.help import HelpScreen
from leva.tui.screens.ingest import IngestScreen
from leva.tui.screens.narrow import NarrowScreen
from leva.tui.screens.search import SearchScreen

__all__ = [
    "AboutScreen",
    "CardScreen",
    "ErrorScreen",
    "HelpScreen",
    "IngestScreen",
    "LevaScreen",
    "NarrowScreen",
    "SearchScreen",
]
