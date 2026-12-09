"""Terminal size thresholds that pick the layout of every screen (UX.md, D-012)."""

from __future__ import annotations

from typing import Final

MIN_COLS: Final = 60
MIN_ROWS: Final = 12
WIDE_COLS: Final = 100


def is_wide(width: int) -> bool:
    """Return True when `width` columns have room for two panes."""
    return width >= WIDE_COLS
