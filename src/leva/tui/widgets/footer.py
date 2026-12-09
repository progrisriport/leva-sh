"""Show the footer: a rule and the key bindings visible on the current screen."""

from __future__ import annotations

from collections.abc import Iterable

from rich.text import Text
from textual.widget import Widget

from leva.tui.theme import STYLE_BORDER, STYLE_SECONDARY

RULE = "─"
PAIR_SEPARATOR = "   "


def format_keys(pairs: Iterable[tuple[str, str]]) -> str:
    """Join `(key, description)` pairs as `key desc` separated by three spaces."""
    return PAIR_SEPARATOR.join(f"{key} {description}" for key, description in pairs)


class FooterBar(Widget):
    """Footer: a `─` rule at full width and the visible key bindings as "key desc" pairs."""

    def on_mount(self) -> None:
        self.screen.bindings_updated_signal.subscribe(self, self._bindings_changed)

    def on_unmount(self) -> None:
        self.screen.bindings_updated_signal.unsubscribe(self)

    def render(self) -> Text:
        """Paint the rule, then the keys cropped to the width (never wrapped)."""
        width = self.size.width
        keys = Text(format_keys(self._pairs()), style=STYLE_SECONDARY, no_wrap=True)
        keys.truncate(width, overflow="crop")
        return Text("\n").join([Text(RULE * width, style=STYLE_BORDER), keys])

    def _bindings_changed(self, _screen: object) -> None:
        self.refresh()

    def _pairs(self) -> list[tuple[str, str]]:
        """Return the visible bindings of the screen, one per action, in screen order."""
        seen: set[str] = set()
        pairs: list[tuple[str, str]] = []
        for active in self.screen.active_bindings.values():
            binding = active.binding
            if not binding.show or binding.action in seen:
                continue
            seen.add(binding.action)
            pairs.append((self.app.get_key_display(binding), binding.description))
        return pairs
