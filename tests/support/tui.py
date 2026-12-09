"""Pilot host app for TUI tests: shows one screen under the Leva theme and records messages."""

from __future__ import annotations

import threading
import time
from collections.abc import Callable, Sequence
from pathlib import Path
from typing import Any, Final, TypeVar

from textual.app import App
from textual.message import Message
from textual.pilot import Pilot
from textual.screen import Screen

from leva.ingest import BuildReport, CancelToken, ProgressSink
from leva.model import IngestError, LevaError
from leva.tui.theme import STYLESHEET, THEME, THEME_NAME

M = TypeVar("M", bound=Message)

WIDE: Final = (120, 40)
MEDIUM: Final = (80, 30)


class HostApp(App[None]):
    """Minimal app with the Leva theme and stylesheet that shows one screen, for Pilot tests.

    Every message that reaches the app is kept in ``received`` so tests can assert on what a
    screen posted (``app.messages_of(OpenCard)``).
    """

    CSS_PATH = STYLESHEET

    def __init__(self, screen_factory: Callable[[], Screen[Any]]) -> None:
        super().__init__()
        self._screen_factory = screen_factory
        self.received: list[Message] = []
        self.register_theme(THEME)
        self.theme = THEME_NAME

    def on_mount(self) -> None:
        self.push_screen(self._screen_factory())

    # Textual has no public catch-all handler: `_on_message` dispatches every message and
    # event, so overriding this private hook is acceptable in test support only.
    async def _on_message(self, message: Message) -> None:
        self.received.append(message)
        await super()._on_message(message)

    def messages_of(self, kind: type[M]) -> list[M]:
        """Return the received messages that are instances of ``kind``, in arrival order."""
        return [message for message in self.received if isinstance(message, kind)]


async def type_text(pilot: Pilot[None], text: str) -> None:
    """Press each character of ``text`` in turn; a space is the ``space`` key."""
    for char in text:
        await pilot.press("space" if char == " " else char)


GATE_TIMEOUT: Final = 5.0


class FakeBuilder:
    """Scripted `Builder` for TUI tests: replays progress calls, then returns or raises.

    Args:
        outcomes: One item per `build` call, in order: a `BuildReport` to return or a
            `LevaError` to raise. The last one repeats.
        script: Called with the progress sink at the start of every build.
        on_success: Called with `target` before a `BuildReport` is returned (tests write the
            fixture index there with `build_fixture_index`).
        gate: When given, `build` waits on it (at most `GATE_TIMEOUT` seconds) after the
            script; if `cancel` is set by then it raises `IngestError("build cancelled")`.

    Attributes:
        calls: `(target, cancel)` of every `build` call, in order.
        cancelled: Set when a build saw the cancel while it waited on the gate.
    """

    def __init__(
        self,
        outcomes: Sequence[BuildReport | LevaError],
        *,
        script: Callable[[ProgressSink], None] | None = None,
        on_success: Callable[[Path], object] | None = None,
        gate: threading.Event | None = None,
    ) -> None:
        if not outcomes:
            raise ValueError("outcomes must not be empty")
        self._outcomes = tuple(outcomes)
        self._script = script
        self._on_success = on_success
        self._gate = gate
        self.calls: list[tuple[Path, CancelToken | None]] = []
        self.cancelled = threading.Event()

    def build(
        self, target: Path, progress: ProgressSink, *, cancel: CancelToken | None = None
    ) -> BuildReport:
        """Replay the script, wait on the gate, then return or raise the next outcome."""
        outcome = self._outcomes[min(len(self.calls), len(self._outcomes) - 1)]
        self.calls.append((target, cancel))
        if self._script is not None:
            self._script(progress)
        if self._gate is not None:
            self._wait(self._gate, cancel)
        if isinstance(outcome, LevaError):
            raise outcome
        if self._on_success is not None:
            self._on_success(target)
        return outcome

    def _wait(self, gate: threading.Event, cancel: CancelToken | None) -> None:
        deadline = time.monotonic() + GATE_TIMEOUT
        while not gate.wait(0.01):
            if (cancel is not None and cancel.is_set()) or time.monotonic() > deadline:
                break
        if cancel is not None and cancel.is_set():
            self.cancelled.set()
            raise IngestError("build cancelled")
