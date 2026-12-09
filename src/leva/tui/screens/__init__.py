"""Screens of the TUI; every screen subclasses `LevaScreen`."""

from __future__ import annotations

from leva.tui.screens.base import LevaScreen
from leva.tui.screens.search import SearchScreen

__all__ = ["LevaScreen", "SearchScreen"]
