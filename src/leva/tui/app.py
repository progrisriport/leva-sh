"""The Textual app: theme, start routing, global keys, card route and the size guard (D-012)."""

from __future__ import annotations

import time
from collections.abc import Callable
from typing import ClassVar, Literal, NamedTuple

from textual import events
from textual.app import App
from textual.binding import Binding, BindingType

from leva.clipboard import Clipboard
from leva.ingest import IndexBuilder
from leva.library import Card, Library
from leva.model import LevaError
from leva.paths import LevaPaths
from leva.tui._confirm import DoublePress
from leva.tui.messages import OpenCard
from leva.tui.screens import (
    CardScreen,
    ErrorScreen,
    HelpScreen,
    LevaScreen,
    NarrowScreen,
    SearchScreen,
)
from leva.tui.screens.narrow import too_small
from leva.tui.screens.search import DEFAULT_DEBOUNCE
from leva.tui.theme import STYLESHEET, THEME, THEME_NAME
from leva.tui.widgets import DEFAULT_DURATION, StatusLine

INDEX_MISSING = "index missing"
REBUILD_HINT = "run leva --rebuild"


class StartTarget(NamedTuple):
    """Where the app starts: the home search, or a name resolved in the app (D-012).

    Attributes:
        kind: `search` opens the home with `value` as the query; `query` and `card` open the
            card named `value` when there is one and fall back to a search for it.
        value: The query or the name.
    """

    kind: Literal["search", "card", "query"]
    value: str


class LevaApp(App[int]):
    """Leva: routes between the search home, the card, help, the size guard and error screens.

    The exit code is the return value: `q` and `Ctrl+C` exit with 0.
    """

    CSS_PATH = STYLESHEET
    ENABLE_COMMAND_PALETTE = False
    BINDINGS: ClassVar[list[BindingType]] = [
        Binding("slash", "focus_search", "search", key_display="/"),
        Binding("question_mark", "help", "help", key_display="?"),
        Binding("q", "quit_app", "quit"),
        Binding("ctrl+c", "quit_app", "quit", show=False, priority=True),
        Binding("r", "rebuild", "rebuild", show=False),
    ]

    def __init__(
        self,
        open_library: Callable[[], Library],
        clipboard: Clipboard,
        builder: IndexBuilder | None,
        start: StartTarget,
        paths: LevaPaths,
        needs_build: bool,
        *,
        debounce: float = DEFAULT_DEBOUNCE,
        status_duration: float = DEFAULT_DURATION,
        clock: Callable[[], float] = time.monotonic,
    ) -> None:
        """Create the app.

        Args:
            open_library: Opens the library; called on mount, never when `needs_build` is set.
            clipboard: Where examples are copied.
            builder: Builds the index; unused until the in-app build exists (T-8.9).
            start: Where to start.
            paths: Locations of data, config and logs.
            needs_build: The index is missing or outdated and cannot be used.
            debounce: Seconds the search waits after the last keystroke; 0 searches at once.
            status_duration: Seconds a status message stays; 0 disables the auto-clear.
            clock: Source of the current time in seconds, for the rebuild double press.
        """
        super().__init__()
        self.register_theme(THEME)
        self.theme = THEME_NAME
        self.paths = paths
        self._open_library = open_library
        self._copier = clipboard  # `App._clipboard` is Textual's own text buffer
        self._builder = builder
        self._start = start
        self._needs_build = needs_build
        self._debounce = debounce
        self._status_duration = status_duration
        self._rebuild_press = DoublePress(clock=clock)
        self._library: Library | None = None
        self._home: SearchScreen | None = None
        self._narrow: NarrowScreen | None = None
        self._routed = False

    @property
    def library(self) -> Library | None:
        """The open library; None until it is opened or when opening it failed."""
        return self._library

    async def on_mount(self) -> None:
        if self._needs_build:
            await self.push_screen(
                ErrorScreen(INDEX_MISSING, REBUILD_HINT, status_duration=self._status_duration)
            )
        else:
            await self._open_and_route()
        self._routed = True
        await self._sync_narrow(self.size.width, self.size.height)

    def on_unmount(self) -> None:
        if self._library is not None:
            self._library.close()

    async def on_resize(self, event: events.Resize) -> None:
        # A resize can arrive while `on_mount` still awaits its pushes: the guard must not end up
        # under the start screens, so `on_mount` makes the first check itself.
        if self._routed:
            await self._sync_narrow(event.size.width, event.size.height)

    async def on_open_card(self, message: OpenCard) -> None:
        message.stop()
        if self._library is not None:
            await self.push_screen(self._card_screen(self._library, message.card))

    async def action_focus_search(self) -> None:
        """Go back to the home screen and focus its search box."""
        home = self._home
        if home is None or self._narrow_on_top():
            return
        while self.screen is not home and len(self.screen_stack) > 1:
            await self.pop_screen()
        home.focus_query()

    async def action_help(self) -> None:
        """Show the key help, or close it when it is already on top."""
        if self._narrow_on_top():
            return
        if isinstance(self.screen, HelpScreen):
            await self.pop_screen()
        else:
            await self.push_screen(HelpScreen(status_duration=self._status_duration))

    def action_quit_app(self) -> None:
        self.exit(0)

    def action_rebuild(self) -> None:
        """Ask for a second press to rebuild (D-013); the build itself comes with T-8.9."""
        status = self._current_status()
        if self._rebuild_press.press():
            self._start_build(status)
        elif status is not None:
            status.hint("press r again to rebuild")

    def _start_build(self, status: StatusLine | None) -> None:
        """Report that the TUI cannot build yet; T-8.9 replaces this with the ingest screen."""
        if status is not None:
            status.error(f"rebuild unavailable: {REBUILD_HINT}")

    async def _open_and_route(self) -> None:
        """Open the library and show the screens for the start target."""
        try:
            self._library = self._open_library()
        except LevaError as exc:
            await self.push_screen(
                ErrorScreen.from_error(exc, status_duration=self._status_duration)
            )
            return
        start = self._start
        home = SearchScreen(
            self._library,
            self._copier,
            query=start.value if start.kind == "search" else "",
            debounce=self._debounce,
            status_duration=self._status_duration,
        )
        self._home = home
        await self.push_screen(home)
        if start.kind != "search":
            await self._open_start_card(self._library, home, start.value)

    async def _open_start_card(self, library: Library, home: SearchScreen, name: str) -> None:
        """Show the card called `name` on top of the home, else search for `name`."""
        try:
            card = library.open(name)
        except LevaError as exc:
            home.status.report(exc)
            return
        if card is None:
            home.set_query(name)
        else:
            await self.push_screen(self._card_screen(library, card))

    def _card_screen(self, library: Library, card: Card) -> CardScreen:
        return CardScreen(library, card, self._copier, status_duration=self._status_duration)

    def _current_status(self) -> StatusLine | None:
        screen = self.screen
        return screen.status if isinstance(screen, LevaScreen) else None

    def _narrow_on_top(self) -> bool:
        return self._narrow is not None and self.screen is self._narrow

    async def _sync_narrow(self, width: int, height: int) -> None:
        """Show the size guard while the terminal is too small and remove it when it is not."""
        if too_small(width, height):
            if self._narrow is None:
                self._narrow = NarrowScreen(width, height, status_duration=self._status_duration)
                await self.push_screen(self._narrow)
            else:
                self._narrow.update_size(width, height)
        elif self._narrow is not None:
            narrow, self._narrow = self._narrow, None
            if self.screen is narrow:
                await self.pop_screen()
