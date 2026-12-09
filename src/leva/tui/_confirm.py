"""Detect the second press of a key within a time window (D-013: rebuild is `r` twice)."""

from __future__ import annotations

import time
from collections.abc import Callable
from typing import Final

REBUILD_WINDOW: Final = 3.0


class DoublePress:
    """Detect a second press within `window` seconds (D-013)."""

    def __init__(
        self,
        window: float = REBUILD_WINDOW,
        clock: Callable[[], float] = time.monotonic,
    ) -> None:
        """Create the detector.

        Args:
            window: Seconds after a first press in which a second one confirms.
            clock: Source of the current time in seconds.

        Raises:
            ValueError: If `window` is not positive.
        """
        if window <= 0:
            raise ValueError(f"window must be > 0, got {window}")
        self._window = window
        self._clock = clock
        self._first: float | None = None

    def press(self) -> bool:
        """Register a press.

        Returns:
            True when an unconsumed first press happened at most `window` seconds ago; the
            pair is consumed, so the next press starts over. Otherwise the press is recorded
            as a first press and False is returned.
        """
        now = self._clock()
        first, self._first = self._first, None
        if first is not None and now - first <= self._window:
            return True
        self._first = now
        return False
