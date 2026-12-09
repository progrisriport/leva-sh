"""Show the header box that every Leva screen starts with."""

from __future__ import annotations

from typing import Final

from textual.widgets import Static

TAGLINE: Final = "less effort, more thought"


class HeaderBox(Static):
    """Header box: `Leva` as the bold accent border title, the tagline inside in secondary."""

    def __init__(self, tagline: str = TAGLINE, *, id: str | None = None) -> None:
        super().__init__(tagline, markup=False, id=id)
        self._tagline = tagline
        self.border_title = "Leva"

    @property
    def tagline(self) -> str:
        """The text shown inside the box."""
        return self._tagline

    @tagline.setter
    def tagline(self, value: str) -> None:
        self._tagline = value
        self.update(value)
