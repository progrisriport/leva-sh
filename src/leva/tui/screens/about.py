"""Show the version, the index facts, the licences and the attribution (UX.md §3.6, D-070)."""

from __future__ import annotations

from collections.abc import Mapping
from typing import ClassVar, Final, TypeAlias

from rich.text import Text
from textual.app import ComposeResult
from textual.binding import Binding, BindingType
from textual.containers import VerticalScroll
from textual.widgets import Static

from leva.library import IndexStats, Library
from leva.model import LevaError
from leva.tui.screens.base import LevaScreen
from leva.tui.theme import STYLE_ACCENT, STYLE_SECONDARY, STYLE_TEXT
from leva.tui.widgets import DEFAULT_DURATION

CODE_LICENCE: Final = "MIT (LICENSE)"
CONTENT_LICENCE: Final = "CC BY 4.0 (LICENSE-CONTENT)"
UNKNOWN: Final = "unknown"
NO_INDEX: Final = "no index yet"

_LABEL_WIDTH: Final = len("subcommands") + 2

Row: TypeAlias = tuple[str, str]


def _macos(meta: Mapping[str, str]) -> str:
    version = meta.get("macos_version", "")
    build = meta.get("macos_build", "")
    if not version:
        return UNKNOWN
    return f"{version} ({build})" if build else version


def _meta_rows(meta: Mapping[str, str]) -> list[Row]:
    return [
        ("built", meta.get("built_at") or UNKNOWN),
        ("macos", _macos(meta)),
        ("leva", meta.get("leva_version") or UNKNOWN),
        ("content", meta.get("content_version") or UNKNOWN),
    ]


def _stats_rows(stats: IndexStats) -> list[Row]:
    return [
        ("entries", str(stats.entries)),
        ("curated", str(stats.curated)),
        ("examples", str(stats.examples)),
        ("subcommands", str(stats.subcommands)),
    ]


def _index_rows(meta: Mapping[str, str] | None, stats: IndexStats | None) -> list[Row]:
    if meta is None:
        return [(NO_INDEX, "")]
    return _meta_rows(meta) + ([] if stats is None else _stats_rows(stats))


def _append_group(text: Text, name: str, rows: list[Row]) -> None:
    """Append a group: its name in accent, then one `label  value` line per row."""
    if text:
        text.append("\n")
    text.append(name, style=STYLE_ACCENT)
    for label, value in rows:
        text.append("\n  ")
        if value:
            text.append(label.ljust(_LABEL_WIDTH), style=STYLE_TEXT)
            text.append(value, style=STYLE_SECONDARY)
        else:
            text.append(label, style=STYLE_SECONDARY)
    text.append("\n")


def about_text(version: str, meta: Mapping[str, str] | None, stats: IndexStats | None) -> Text:
    """Render the About body: groups `leva`, `index`, `licences` and `attribution`.

    The group name is in the accent colour, the label column in the text colour and the value in
    the secondary colour. A meta key the index lacks shows `UNKNOWN`. With `meta` None the index
    group is the single line `NO_INDEX`; the `attribution` group is left out when `meta` is
    None or its `attribution` text is blank. The attribution is plain text and wraps with the
    widget, it is never cropped.

    Args:
        version: The running Leva version.
        meta: The meta items of the index, or None when there is no index to read.
        stats: The counts of the index; without them the count rows are left out.

    Returns:
        The text; `.plain` is usable without a screen.
    """
    text = Text()
    _append_group(text, "leva", [("version", version)])
    _append_group(text, "index", _index_rows(meta, stats))
    _append_group(text, "licences", [("code", CODE_LICENCE), ("content", CONTENT_LICENCE)])
    attribution = " ".join((meta or {}).get("attribution", "").split())
    if attribution:
        text.append("\n")
        text.append("attribution", style=STYLE_ACCENT)
        text.append("\n")
        text.append(attribution, style=STYLE_SECONDARY)
    text.rstrip()
    return text


class AboutScreen(LevaScreen):
    """About box over the chrome: version, index facts, licences, attribution; Esc closes it."""

    BINDINGS: ClassVar[list[BindingType]] = [
        Binding("escape", "close", "close", key_display="Esc"),
    ]

    def __init__(
        self,
        library: Library | None,
        *,
        version: str,
        status_duration: float = DEFAULT_DURATION,
    ) -> None:
        """Create the screen.

        Args:
            library: Where the index facts come from; None when there is no index.
            version: The running Leva version.
            status_duration: Seconds a status message stays; 0 disables the auto-clear.
        """
        super().__init__(status_duration=status_duration)
        self._library = library
        self._version = version

    def compose_body(self) -> ComposeResult:
        body = Static(
            about_text(self._version, None, None), id="about-body", classes="box", markup=False
        )
        body.border_title = "About"
        with VerticalScroll():
            yield body

    def on_mount(self) -> None:
        """Read the index facts; a failure is reported and the text shows `NO_INDEX`."""
        meta: Mapping[str, str] | None = None
        stats: IndexStats | None = None
        if self._library is not None:
            try:
                meta = self._library.meta()
                stats = self._library.stats()
            except LevaError as exc:
                meta, stats = None, None
                self.status.report(exc)
        self.query_one("#about-body", Static).update(about_text(self._version, meta, stats))

    def action_close(self) -> None:
        self.app.pop_screen()
