"""Build the index inside the TUI: phase progress, the failure line and the hand-over (D-068)."""

from __future__ import annotations

import threading
import time
from collections.abc import Callable, Mapping
from dataclasses import dataclass, replace
from pathlib import Path
from types import MappingProxyType
from typing import ClassVar, Final, Protocol

from rich.text import Text
from textual.app import ComposeResult
from textual.binding import Binding, BindingType
from textual.containers import Vertical
from textual.message import Message
from textual.widgets import Static
from textual.worker import Worker, WorkerState

from leva.ingest import BuildReport, CancelToken, ProgressSink
from leva.model import LevaError
from leva.tui.screens.base import LevaScreen
from leva.tui.theme import STYLE_ACCENT, STYLE_ERROR, STYLE_SECONDARY
from leva.tui.widgets import DEFAULT_DURATION

PROGRESS_INTERVAL: Final = 0.05
BAR_WIDTH: Final = 20
FIRST_RUN_TAGLINE: Final = "Building your local index (first run only)"
REBUILD_TAGLINE: Final = "Rebuilding your local index"
LOCAL_NOTE: Final = "Everything stays on this Mac."
PHASE_LABELS: Final[Mapping[str, str]] = MappingProxyType(
    {
        "scan": "Scanning the system",
        "render": "Reading man pages",
        "enrich": "Adding curated content",
        "write": "Writing the index",
        "finalize": "Finishing up",
    }
)

_FILLED: Final = "█"
_EMPTY: Final = "░"
_LABEL_GAP: Final = 2


class Builder(Protocol):
    """Port: what the screen needs from `leva.ingest.IndexBuilder`."""

    def build(
        self, target: Path, progress: ProgressSink, *, cancel: CancelToken | None = None
    ) -> BuildReport:
        """Build the index at `target`, reporting to `progress`; raises `LevaError`."""
        ...


@dataclass(frozen=True, slots=True)
class PhaseProgress:
    """One phase of the build: its name, its size (None when unknown) and the units done."""

    name: str
    total: int | None
    done: int = 0


@dataclass(frozen=True, slots=True)
class ProgressState:
    """The phases started so far (the last one is running) and the warnings counted."""

    phases: tuple[PhaseProgress, ...] = ()
    warnings: int = 0


class ThrottledProgress:
    """A `ProgressSink` that keeps the state and publishes it at most once per interval.

    A phase start is published at once; advances and warnings only when `interval` seconds have
    passed since the last publication. Nothing is published once `cancel` is set, so a build
    that is being cancelled never blocks on the UI. Pure: no Textual, the caller injects
    `publish`.
    """

    def __init__(
        self,
        publish: Callable[[ProgressState], None],
        *,
        interval: float = PROGRESS_INTERVAL,
        clock: Callable[[], float] = time.monotonic,
        cancel: CancelToken | None = None,
    ) -> None:
        """Create the sink.

        Args:
            publish: Receives every published state; runs in the thread that reports.
            interval: Minimum seconds between two advance-driven publications; 0 publishes all.
            clock: Source of the current time in seconds.
            cancel: Token that stops all publication once it is set.

        Raises:
            ValueError: If `interval` is negative.
        """
        if interval < 0:
            raise ValueError(f"interval must be >= 0, got {interval}")
        self._publish = publish
        self._interval = interval
        self._clock = clock
        self._cancel = cancel
        self._state = ProgressState()
        self._last_publish = float("-inf")
        self._lock = threading.Lock()

    @property
    def state(self) -> ProgressState:
        """The current state, whether or not it was published."""
        with self._lock:
            return self._state

    def phase(self, name: str, total: int | None) -> None:
        """Start a phase and publish at once."""
        with self._lock:
            self._state = replace(
                self._state, phases=(*self._state.phases, PhaseProgress(name, total))
            )
            state = self._due(force=True)
        self._emit(state)

    def advance(self, n: int = 1) -> None:
        """Count `n` units on the last phase; ignored before the first phase."""
        with self._lock:
            phases = self._state.phases
            if not phases:
                return
            last = replace(phases[-1], done=phases[-1].done + n)
            self._state = replace(self._state, phases=(*phases[:-1], last))
            state = self._due()
        self._emit(state)

    def warn(self, message: str) -> None:  # noqa: ARG002 - ProgressSink signature; only counted
        """Count one warning; the text is not shown."""
        with self._lock:
            self._state = replace(self._state, warnings=self._state.warnings + 1)
            state = self._due()
        self._emit(state)

    def _due(self, *, force: bool = False) -> ProgressState | None:
        """The state to publish now, or None when throttled or cancelled (lock held)."""
        if self._cancel is not None and self._cancel.is_set():
            return None
        now = self._clock()
        if not force and now - self._last_publish < self._interval:
            return None
        self._last_publish = now
        return self._state

    def _emit(self, state: ProgressState | None) -> None:
        if state is not None:
            self._publish(state)


def render_progress(state: ProgressState) -> Text:
    """Render one line per phase, then a warnings line when there are warnings.

    A phase of known size shows `done / total`, a bar and a percentage; one of unknown size
    shows `done` once a later phase has started and `working` while it is the last.
    """
    if not state.phases:
        return Text("starting", style=STYLE_SECONDARY)
    labels = [PHASE_LABELS.get(phase.name, phase.name) for phase in state.phases]
    width = max(len(label) for label in (*PHASE_LABELS.values(), *labels)) + _LABEL_GAP
    lines: list[Text] = []
    for index, (phase, label) in enumerate(zip(state.phases, labels, strict=True)):
        line = Text(label.ljust(width))
        if phase.total is None:
            line.append("working" if index == len(state.phases) - 1 else "done")
        else:
            _append_bar(line, phase.done, phase.total)
        lines.append(line)
    if state.warnings:
        lines.append(Text(f"warnings: {state.warnings}", style=STYLE_SECONDARY))
    return Text("\n").join(lines)


def _append_bar(line: Text, done: int, total: int) -> None:
    """Append `done / total`, the bar and the percentage; an empty phase counts as full."""
    shown = min(done, total)
    filled = BAR_WIDTH if total == 0 else shown * BAR_WIDTH // total
    percent = 100 if total == 0 else shown * 100 // total
    line.append(f"{done} / {total}   ")
    line.append(_FILLED * filled, style=STYLE_ACCENT)
    line.append(_EMPTY * (BAR_WIDTH - filled), style=STYLE_SECONDARY)
    line.append(f"  {percent:>3}%")


class IngestScreen(LevaScreen):
    """Runs `Builder.build` in a thread worker and shows its phases (UX §3.4).

    Posts `Finished` when the build returned; a failure stays on the screen as a red line with
    its hint. `Esc` goes back only when the build is over, failed, and there is a screen below
    (a rebuild; the first run has nothing to go back to).
    """

    BINDINGS: ClassVar[list[BindingType]] = [
        Binding("escape", "close", "back", key_display="Esc"),
    ]

    class Finished(Message):
        """Posted when the build returned a report."""

        def __init__(self, report: BuildReport) -> None:
            super().__init__()
            self.report = report

    def __init__(
        self,
        builder: Builder,
        target: Path,
        *,
        first_run: bool,
        interval: float = PROGRESS_INTERVAL,
        clock: Callable[[], float] = time.monotonic,
        status_duration: float = DEFAULT_DURATION,
    ) -> None:
        """Create the screen.

        Args:
            builder: Builds the index.
            target: Where the index is written.
            first_run: True when there is no index to go back to (changes the tagline and
                disables `Esc`).
            interval: Seconds between two progress refreshes.
            clock: Source of the current time for the throttle.
            status_duration: Seconds a status message stays; 0 disables the auto-clear.
        """
        super().__init__(
            tagline=FIRST_RUN_TAGLINE if first_run else REBUILD_TAGLINE,
            status_duration=status_duration,
        )
        self._builder = builder
        self._target = target
        self._first_run = first_run
        self._interval = interval
        self._clock = clock
        self._cancel = threading.Event()
        self._running = False
        self._error: LevaError | None = None
        self._progress = ProgressState()
        self._worker: Worker[BuildReport | LevaError] | None = None

    @property
    def running(self) -> bool:
        """True from mount until the build worker finished."""
        return self._running

    @property
    def error(self) -> LevaError | None:
        """The failure of the build; None while it runs and on success."""
        return self._error

    @property
    def progress(self) -> ProgressState:
        """The last progress state shown."""
        return self._progress

    def compose_body(self) -> ComposeResult:
        box = Vertical(id="ingest-box", classes="box")
        box.border_title = "Index"
        with box:
            yield Static(render_progress(self._progress), id="ingest-progress", markup=False)
            error = Static("", id="ingest-error", markup=False)
            error.display = False
            yield error
            yield Static(Text(LOCAL_NOTE, style=STYLE_SECONDARY), id="ingest-note", markup=False)

    def on_mount(self) -> None:
        self._running = True
        self._worker = self.run_worker(self._run, thread=True, name="ingest")

    def on_unmount(self) -> None:
        self.cancel()

    def cancel(self) -> None:
        """Ask the build to stop at its next check; calling it again does nothing."""
        self._cancel.set()

    def check_action(
        self,
        action: str,
        parameters: tuple[object, ...],  # noqa: ARG002 - signature fixed by Textual
    ) -> bool | None:
        """Enable `close` only when the build is over and there is a screen to go back to."""
        if action == "close":
            return not self._running and not self._first_run
        return True

    async def action_close(self) -> None:
        """Go back to the screen below."""
        await self.app.pop_screen()

    def on_worker_state_changed(self, event: Worker.StateChanged) -> None:
        if event.worker is not self._worker or event.state is not WorkerState.SUCCESS:
            return
        if not self.is_attached:
            return
        result = event.worker.result
        self._running = False
        if isinstance(result, LevaError):
            self._fail(result)
        elif isinstance(result, BuildReport):
            self.post_message(self.Finished(result))
        self.refresh_bindings()

    def _run(self) -> BuildReport | LevaError:
        """Build in the worker thread; user-facing failures are returned, others crash."""
        sink = ThrottledProgress(
            self._publish, interval=self._interval, clock=self._clock, cancel=self._cancel
        )
        try:
            return self._builder.build(self._target, sink, cancel=self._cancel)
        except LevaError as exc:
            return exc

    def _publish(self, state: ProgressState) -> None:
        self.app.call_from_thread(self._show_progress, state)

    def _show_progress(self, state: ProgressState) -> None:
        self._progress = state
        self.query_one("#ingest-progress", Static).update(render_progress(state))

    def _fail(self, exc: LevaError) -> None:
        self._error = exc
        text = Text(exc.message, style=STYLE_ERROR)
        if exc.hint:
            text.append("\n")
            text.append(exc.hint, style=STYLE_SECONDARY)
        box = self.query_one("#ingest-error", Static)
        box.update(text)
        box.display = True
        self.status.report(exc)
