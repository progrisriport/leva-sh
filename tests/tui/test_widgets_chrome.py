"""Chrome widgets and base screen: HeaderBox, FooterBar, StatusLine, LevaScreen, HostApp."""

from __future__ import annotations

from collections.abc import Callable
from typing import Any, ClassVar

import pytest
from textual.app import ComposeResult
from textual.binding import Binding
from textual.color import Color
from textual.geometry import Region
from textual.message import Message
from textual.widget import Widget
from textual.widgets import Static

from leva.model import LevaError
from leva.tui import theme
from leva.tui.screens import LevaScreen
from leva.tui.widgets import (
    DEFAULT_DURATION,
    TAGLINE,
    FooterBar,
    HeaderBox,
    StatusLine,
    Tone,
    fit_keys,
    format_keys,
)
from tests.support.tui import HostApp

SIZE = (80, 24)
TONE_COLOURS: dict[Tone, str] = {
    "success": theme.SUCCESS,
    "error": theme.ERROR,
    "caution": theme.ACCENT,
    "hint": theme.SECONDARY,
}
TONE_CLASSES = tuple(f"-{tone}" for tone in TONE_COLOURS)


class Ping(Message):
    """Custom message used to prove that `HostApp.received` records what a screen posts."""


class Pong(Message):
    """A message nobody posts: `messages_of` must filter it out."""


class Alpha(Static, can_focus=True):
    BINDINGS: ClassVar[list[Binding]] = [Binding("a", "noop", "alpha")]

    def action_noop(self) -> None:
        return None


class Beta(Static, can_focus=True):
    BINDINGS: ClassVar[list[Binding]] = [Binding("b", "noop", "beta")]

    def action_noop(self) -> None:
        return None


class Chrome(LevaScreen):
    BINDINGS: ClassVar[list[Binding]] = [
        Binding("x", "noop", "do x"),
        Binding("y", "noop", "hidden", show=False),
        Binding("z", "noop", "same action"),
    ]

    def compose_body(self) -> ComposeResult:
        yield Static("body text")

    def action_noop(self) -> None:
        return None


class Focusing(LevaScreen):
    def compose_body(self) -> ComposeResult:
        yield Alpha("first", id="alpha")
        yield Beta("second", id="beta")


def host(factory: Callable[[], Any] = Chrome) -> HostApp:
    return HostApp(factory)


def lines_of(widget: Widget) -> list[str]:
    """Return the text the widget paints, line by line (goes through the styles cache)."""
    region = Region(0, 0, widget.outer_size.width, widget.outer_size.height)
    return [strip.text for strip in widget.render_lines(region)]


# 1. format_keys


def test_format_keys_joins_pairs_with_three_spaces() -> None:
    assert format_keys([("/", "search"), ("?", "help")]) == "/ search   ? help"


def test_format_keys_of_nothing_is_empty() -> None:
    assert format_keys([]) == ""


# 2. HeaderBox


async def test_header_shows_accent_bold_title_and_secondary_tagline() -> None:
    app = host()
    async with app.run_test(size=SIZE) as pilot:
        await pilot.pause()
        header = app.screen.query_one(HeaderBox)
        assert header.border_title == "Leva"
        assert header.tagline == TAGLINE == "less effort, more thought"
        assert header.content == TAGLINE
        assert header.styles.border_title_color == Color.parse(theme.ACCENT)
        assert header.styles.border_title_style.bold
        assert header.styles.color == Color.parse(theme.SECONDARY)
        assert header.styles.border_top[0] == "solid"
        assert header.styles.border_top[1] == Color.parse(theme.BORDER)


async def test_header_tagline_setter_updates_the_shown_text() -> None:
    app = host()
    async with app.run_test(size=SIZE) as pilot:
        header = app.screen.query_one(HeaderBox)
        header.tagline = "building the index"
        await pilot.pause()
        assert header.tagline == "building the index"
        assert header.content == "building the index"
        assert "building the index" in "".join(lines_of(header))


async def test_header_keeps_square_brackets_literal() -> None:
    app = host(lambda: Chrome(tagline="a [b] c"))
    async with app.run_test(size=SIZE) as pilot:
        await pilot.pause()
        assert "a [b] c" in "".join(lines_of(app.screen.query_one(HeaderBox)))


# 3. FooterBar


async def test_footer_rule_follows_the_terminal_width() -> None:
    app = host()
    async with app.run_test(size=SIZE) as pilot:
        await pilot.pause()
        footer = app.screen.query_one(FooterBar)
        assert footer.size.width == 80
        assert lines_of(footer)[0] == "─" * 80
        await pilot.resize_terminal(70, 24)
        await pilot.pause()
        assert footer.size.width == 70
        assert lines_of(footer)[0] == "─" * 70


async def test_footer_shows_visible_bindings_once_per_action() -> None:
    app = host()
    async with app.run_test(size=SIZE) as pilot:
        await pilot.pause()
        keys_line = lines_of(app.screen.query_one(FooterBar))[1]
        assert "x do x" in keys_line
        assert "hidden" not in keys_line
        assert "same action" not in keys_line


async def test_footer_keys_are_cropped_never_wrapped() -> None:
    app = host()
    async with app.run_test(size=(60, 12)) as pilot:
        await pilot.pause()
        footer = app.screen.query_one(FooterBar)
        await pilot.resize_terminal(6, 12)
        await pilot.pause()
        assert footer.size.height == 2
        assert footer.size.width == 6
        rows = lines_of(footer)
        assert rows[0] == "─" * 6
        assert len(rows) == 2
        assert rows[1].strip() != ""
        assert len(rows[1]) <= 6


def test_fit_keys_drops_the_pairs_that_do_not_fit_whole() -> None:
    pairs = [("/", "search"), ("?", "help"), ("q", "quit")]
    assert fit_keys(pairs, 26) == "/ search   ? help   q quit"
    assert fit_keys(pairs, 25) == "/ search   ? help"
    assert fit_keys(pairs, 16) == "/ search"


def test_fit_keys_crops_the_first_pair_when_not_even_that_fits() -> None:
    assert fit_keys([("/", "search"), ("?", "help")], 5) == "/ sea"
    assert fit_keys([], 5) == ""


async def test_footer_uses_secondary_for_keys_and_border_for_the_rule() -> None:
    app = host()
    async with app.run_test(size=SIZE) as pilot:
        await pilot.pause()
        text = app.screen.query_one(FooterBar).render()
        rule, keys = text.plain.split("\n")
        assert rule == "─" * 80
        assert "x do x" in keys
        assert [(span.start, span.end, span.style) for span in text.spans] == [
            (0, 80, theme.STYLE_BORDER),
            (81, 81 + len(keys), theme.STYLE_SECONDARY),
        ]


# 4. FooterBar follows the focus


async def test_footer_updates_when_focus_changes() -> None:
    app = host(Focusing)
    async with app.run_test(size=SIZE) as pilot:
        await pilot.pause()
        footer = app.screen.query_one(FooterBar)
        assert app.focused is app.screen.query_one("#alpha")
        first = lines_of(footer)[1]
        assert "a alpha" in first
        assert "b beta" not in first
        await pilot.press("tab")
        await pilot.pause()
        assert app.focused is app.screen.query_one("#beta")
        second = lines_of(footer)[1]
        assert "b beta" in second
        assert "a alpha" not in second


# 5-7. StatusLine


@pytest.mark.parametrize("tone", list(TONE_COLOURS))
async def test_status_tone_sets_message_class_and_palette_colour(tone: Tone) -> None:
    app = host(lambda: Chrome(status_duration=0))
    async with app.run_test(size=SIZE) as pilot:
        status = app.screen.query_one(StatusLine)
        assert status.message == ""
        assert status.tone is None
        getattr(status, tone)("copied: ls -la")
        await pilot.pause()
        assert status.message == "copied: ls -la"
        assert status.tone == tone
        for name in TONE_CLASSES:
            assert status.has_class(name) is (name == f"-{tone}")
        assert status.styles.color == Color.parse(TONE_COLOURS[tone])
        assert "copied: ls -la" in "".join(lines_of(status))


async def test_status_message_is_shown_literally_without_markup() -> None:
    app = host(lambda: Chrome(status_duration=0))
    async with app.run_test(size=SIZE) as pilot:
        status = app.screen.query_one(StatusLine)
        status.success("copied: ls [a-z]*")
        await pilot.pause()
        assert "copied: ls [a-z]*" in "".join(lines_of(status))


async def test_status_text_is_normalised_to_one_line() -> None:
    app = host(lambda: Chrome(status_duration=0))
    async with app.run_test(size=SIZE) as pilot:
        status = app.screen.query_one(StatusLine)
        status.success("a\n  b")
        await pilot.pause()
        assert status.message == "a b"


@pytest.mark.parametrize("blank", ["", "   ", "\n\t "])
async def test_status_blank_text_clears(blank: str) -> None:
    app = host(lambda: Chrome(status_duration=0))
    async with app.run_test(size=SIZE) as pilot:
        status = app.screen.query_one(StatusLine)
        status.error("boom")
        status.success(blank)
        await pilot.pause()
        assert status.message == ""
        assert status.tone is None
        assert not any(status.has_class(name) for name in TONE_CLASSES)


async def test_status_clear_removes_message_tone_and_class() -> None:
    app = host(lambda: Chrome(status_duration=0))
    async with app.run_test(size=SIZE) as pilot:
        status = app.screen.query_one(StatusLine)
        status.hint("press r again")
        status.clear()
        await pilot.pause()
        assert (status.message, status.tone) == ("", None)
        assert not any(status.has_class(name) for name in TONE_CLASSES)


async def test_status_report_joins_message_and_hint() -> None:
    app = host(lambda: Chrome(status_duration=0))
    async with app.run_test(size=SIZE) as pilot:
        status = app.screen.query_one(StatusLine)
        status.report(LevaError("index unreadable", hint="run leva --rebuild"))
        await pilot.pause()
        assert status.tone == "error"
        assert status.message == "index unreadable: run leva --rebuild"
        status.report(LevaError("index unreadable"))
        await pilot.pause()
        assert status.tone == "error"
        assert status.message == "index unreadable"


# 8-10. StatusLine timing


class StubTimer:
    def __init__(self, delay: float, callback: Callable[[], None]) -> None:
        self.delay = delay
        self.callback = callback
        self.stopped = False

    def stop(self) -> None:
        self.stopped = True


def record_timers(status: StatusLine, monkeypatch: pytest.MonkeyPatch) -> list[StubTimer]:
    timers: list[StubTimer] = []

    def fake_set_timer(delay: float, callback: Callable[[], None]) -> StubTimer:
        timer = StubTimer(delay, callback)
        timers.append(timer)
        return timer

    monkeypatch.setattr(status, "set_timer", fake_set_timer)
    return timers


async def test_status_zero_duration_never_clears_and_starts_no_timer(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    app = host(lambda: Chrome(status_duration=0))
    async with app.run_test(size=SIZE) as pilot:
        status = app.screen.query_one(StatusLine)
        timers = record_timers(status, monkeypatch)
        status.success("copied: ls")
        await pilot.pause()
        assert status.message == "copied: ls"
        assert timers == []


async def test_status_default_duration_arms_a_timer_that_clears(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    app = host()
    async with app.run_test(size=SIZE) as pilot:
        status = app.screen.query_one(StatusLine)
        timers = record_timers(status, monkeypatch)
        status.success("one")
        await pilot.pause()
        assert [timer.delay for timer in timers] == [DEFAULT_DURATION] == [3.0]
        timers[0].callback()
        await pilot.pause()
        assert status.message == ""
        assert status.tone is None


async def test_status_stale_timer_does_not_clear_a_newer_message(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    app = host()
    async with app.run_test(size=SIZE) as pilot:
        status = app.screen.query_one(StatusLine)
        timers = record_timers(status, monkeypatch)
        status.success("one")
        status.success("two")
        assert len(timers) == 2
        assert timers[0].stopped
        assert not timers[1].stopped
        timers[0].callback()
        await pilot.pause()
        assert status.message == "two"
        timers[1].callback()
        await pilot.pause()
        assert status.message == ""


async def test_status_clear_stops_the_pending_timer(monkeypatch: pytest.MonkeyPatch) -> None:
    app = host()
    async with app.run_test(size=SIZE) as pilot:
        status = app.screen.query_one(StatusLine)
        timers = record_timers(status, monkeypatch)
        status.error("boom")
        status.clear()
        await pilot.pause()
        assert timers[0].stopped
        status.success("two")
        timers[0].callback()
        await pilot.pause()
        assert status.message == "two"


def test_status_negative_duration_is_a_programmer_error() -> None:
    with pytest.raises(ValueError, match="duration"):
        StatusLine(-1)


# 11. LevaScreen layout


async def test_screen_stacks_header_body_status_and_footer() -> None:
    app = host()
    async with app.run_test(size=SIZE) as pilot:
        await pilot.pause()
        screen = app.screen
        assert isinstance(screen, LevaScreen)
        assert screen.header is screen.query_one(HeaderBox)
        assert screen.status is screen.query_one(StatusLine)
        header, status = screen.header.region, screen.status.region
        footer, body = screen.query_one(FooterBar).region, screen.query_one("#body").region
        assert (header.y, header.height) == (0, 3)
        assert (footer.y, footer.height) == (22, 2)
        assert (status.y, status.height) == (21, 1)
        assert (body.y, body.height) == (3, 18)
        assert body.width == header.width == status.width == footer.width == 80
        body_widget = screen.query_one("#body")
        assert [child.__class__ for child in body_widget.children] == [Static]
        assert "body text" in "".join(lines_of(screen.query_one("#body Static")))


async def test_screen_default_body_is_empty() -> None:
    app = host(LevaScreen)
    async with app.run_test(size=SIZE) as pilot:
        await pilot.pause()
        assert list(app.screen.query_one("#body").children) == []
        assert app.screen.query_one(HeaderBox).tagline == TAGLINE


# 12. HostApp.received


async def test_host_app_records_messages_posted_by_a_screen() -> None:
    app = host()
    async with app.run_test(size=SIZE) as pilot:
        await pilot.pause()
        app.screen.post_message(Ping())
        await pilot.pause()
        pings = app.messages_of(Ping)
        assert len(pings) == 1
        assert pings[0] in app.received
        assert app.messages_of(Pong) == []
