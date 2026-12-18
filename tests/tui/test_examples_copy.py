"""ExampleList, copy_example and the `c` / Enter / click copy flow of the card and the preview."""

from __future__ import annotations

from typing import Any, cast

import pytest
from textual.app import ComposeResult
from textual.geometry import Region
from textual.widget import Widget

from leva.clipboard import FakeClipboard
from leva.library import Card, Library
from leva.model import Entry, Example, Kind, Origin
from leva.placeholders import to_plain
from leva.tui._copy import NO_SELECTION, copy_example
from leva.tui.messages import CopyRequested
from leva.tui.screens import CardScreen, LevaScreen, SearchScreen
from leva.tui.theme import STYLE_ACCENT
from leva.tui.widgets import (
    TLDR_LABEL,
    CardView,
    ExampleList,
    FooterBar,
    StatusLine,
    example_prompt,
)
from tests.support.tui import MEDIUM, WIDE, HostApp, type_text


def opened(library: Library, name: str) -> Card:
    card = library.open(name)
    assert card is not None
    return card


def make_example(
    cmd: str = "ls -la",
    *,
    id: str = "demo-ls",
    desc: str = "List files",
    source: Any = "curated",
    danger: str | None = None,
) -> Example:
    return Example(id=id, desc=desc, cmd=cmd, source=source, verified="none", danger=danger)


def make_card(examples: tuple[Example, ...]) -> Card:
    entry = Entry(
        id=1,
        name="demo",
        section="1",
        kind=Kind.EXECUTABLE,
        origin=Origin.MACOS,
        summary="does a thing",
        path=None,
        has_man=True,
        curated=True,
    )
    return Card(
        entry=entry,
        explain="",
        notes=(),
        examples=examples,
        subcommands=(),
        related=(),
        sections=(),
        breadcrumb=("demo",),
        summary=entry.summary,
    )


def card_app(library: Library, name: str, clipboard: FakeClipboard) -> HostApp:
    card = opened(library, name)
    return HostApp(lambda: CardScreen(library, card, clipboard, status_duration=0))


def status_of(app: HostApp) -> StatusLine:
    return cast(LevaScreen, app.screen).status


def view_of(app: HostApp) -> CardView:
    return app.screen.query_one(CardView)


def shown_text(widget: Widget) -> str:
    """The text a widget paints, line by line."""
    region = Region(0, 0, widget.size.width, widget.size.height)
    return "\n".join(strip.text for strip in widget.render_lines(region))


def option_texts(examples: ExampleList) -> list[str]:
    return [str(examples.get_option_at_index(i).prompt) for i in range(examples.option_count)]


class _ListScreen(LevaScreen):
    """Hosts a bare `ExampleList` and the messages it posts."""

    def __init__(self, examples: tuple[Example, ...], **options: Any) -> None:
        super().__init__(status_duration=0)
        self._examples = examples
        self._options = options

    def compose_body(self) -> ComposeResult:
        yield ExampleList(self._examples, id="list", **self._options)


class _BareCardScreen(LevaScreen):
    """Hosts a bare `CardView` showing `card` with its own clipboard handler."""

    def __init__(self, card: Card, clipboard: FakeClipboard) -> None:
        super().__init__(status_duration=0)
        self._card = card
        self._clipboard = clipboard

    def compose_body(self) -> ComposeResult:
        yield CardView()

    def on_mount(self) -> None:
        view = self.query_one(CardView)
        view.show(self._card)
        view.focus_content()

    def on_copy_requested(self, message: CopyRequested) -> None:
        message.stop()
        copy_example(self._clipboard, self.status, message.example)


class _StatusScreen(LevaScreen):
    pass


# --- example_prompt ---------------------------------------------------------------------------


def test_example_prompt_is_the_description_and_the_plain_command() -> None:
    example = make_example("tar -czf {{archive.tar.gz}} {{folder}}", desc="Pack a folder")

    prompt = example_prompt(example)

    assert prompt.plain == "Pack a folder\n  tar -czf archive.tar.gz folder"
    assert prompt.spans == []


def test_example_prompt_adds_the_danger_line_in_accent() -> None:
    example = make_example("rm -rf {{folder}}", desc="Delete it", danger="no Trash, no undo")

    prompt = example_prompt(example)

    lines = prompt.plain.split("\n")
    assert lines == ["Delete it", "  rm -rf folder", "  [danger] no Trash, no undo"]
    assert len(prompt.spans) == 1
    span = prompt.spans[0]
    assert prompt.plain[span.start : span.end] == "  [danger] no Trash, no undo"
    assert span.style == STYLE_ACCENT


def test_example_prompt_keeps_brackets_and_a_continued_command_whole() -> None:
    example = make_example("echo [x] \\\n  {{y}}")

    assert example_prompt(example).plain == "List files\n  echo [x] \\\n  y"


# --- ExampleList ------------------------------------------------------------------------------


async def test_show_lists_curated_then_the_disabled_tldr_label_then_tldr(library: Library) -> None:
    examples = opened(library, "tar").examples
    app = HostApp(lambda: _ListScreen(examples))
    async with app.run_test(size=MEDIUM) as pilot:
        await pilot.pause()
        shown = app.screen.query_one(ExampleList)

        assert shown.examples == examples
        assert [e.source for e in examples] == ["curated"] * 3 + ["tldr"]
        assert shown.option_count == 5
        label = shown.get_option_at_index(3)
        assert str(label.prompt) == TLDR_LABEL == "from tldr-pages"
        assert label.disabled is True
        assert not any(shown.get_option_at_index(i).disabled for i in (0, 1, 2, 4))
        assert shown.highlighted == 0
        assert shown.selected == examples[0]


async def test_show_with_only_tldr_examples_highlights_the_first_after_the_label(
    library: Library,
) -> None:
    examples = opened(library, "ps").examples
    app = HostApp(lambda: _ListScreen(examples))
    async with app.run_test(size=MEDIUM) as pilot:
        await pilot.pause()
        shown = app.screen.query_one(ExampleList)

        assert len(examples) == 3
        assert str(shown.get_option_at_index(0).prompt) == TLDR_LABEL
        assert shown.option_count == 4
        assert shown.highlighted == 1
        assert shown.selected == examples[0]


async def test_limit_keeps_the_first_examples_and_drops_the_label(library: Library) -> None:
    examples = opened(library, "tar").examples
    app = HostApp(lambda: _ListScreen(examples, limit=3))
    async with app.run_test(size=MEDIUM) as pilot:
        await pilot.pause()
        shown = app.screen.query_one(ExampleList)

        assert shown.examples == examples[:3]
        assert shown.option_count == 3
        assert TLDR_LABEL not in option_texts(shown)


async def test_show_replaces_the_rows_and_an_empty_list_has_no_selection() -> None:
    first = (make_example(id="demo-a"), make_example("pwd", id="demo-b"))
    app = HostApp(lambda: _ListScreen(first))
    async with app.run_test(size=MEDIUM) as pilot:
        await pilot.pause()
        shown = app.screen.query_one(ExampleList)
        assert shown.option_count == 2

        shown.show(())

        assert shown.examples == ()
        assert shown.option_count == 0
        assert shown.selected is None


def test_example_list_rejects_a_limit_below_one() -> None:
    with pytest.raises(ValueError, match="limit"):
        ExampleList(limit=0)


# --- copy on a card ---------------------------------------------------------------------------


async def test_c_copies_the_first_example_and_the_overview_list_has_the_focus(
    library: Library,
) -> None:
    clipboard = FakeClipboard()
    app = card_app(library, "tar", clipboard)
    async with app.run_test(size=MEDIUM) as pilot:
        await pilot.pause()
        assert app.focused is app.screen.query_one("#overview-examples")

        await pilot.press("c")
        await pilot.pause()

        assert clipboard.last == "tar -czf archive.tar.gz folder"
        status = status_of(app)
        assert status.tone == "success"
        assert status.message == "copied: tar -czf archive.tar.gz folder"


async def test_overview_shows_the_top_three_examples_only(library: Library) -> None:
    app = card_app(library, "tar", FakeClipboard())
    async with app.run_test(size=MEDIUM) as pilot:
        await pilot.pause()

        overview = app.screen.query_one("#overview-examples", ExampleList)
        assert overview.examples == opened(library, "tar").examples[:3]
        assert view_of(app).selected_example == overview.examples[0]


async def test_down_then_c_copies_the_second_example(library: Library) -> None:
    clipboard = FakeClipboard()
    app = card_app(library, "tar", clipboard)
    async with app.run_test(size=MEDIUM) as pilot:
        await pilot.pause()

        await pilot.press("down", "c")
        await pilot.pause()

        assert clipboard.last == "tar -xf archive.tar.gz"


@pytest.mark.parametrize("tab", ["overview", "examples"])
async def test_j_and_k_move_the_selected_example_like_down_and_up(
    library: Library, tab: str
) -> None:
    clipboard = FakeClipboard()
    app = card_app(library, "tar", clipboard)
    async with app.run_test(size=MEDIUM) as pilot:
        await pilot.pause()
        if tab != "overview":
            await pilot.press("2")

        await pilot.press("j", "c", "k", "c")
        await pilot.pause()

        assert clipboard.history == ("tar -xf archive.tar.gz", "tar -czf archive.tar.gz folder")


async def test_select_tab_moves_the_focus_before_any_further_message(library: Library) -> None:
    # A key typed right after the tab key must reach the new tab's list: the focus may not
    # wait for a later message or refresh (the race that made the gate flaky under load).
    app = card_app(library, "tar", FakeClipboard())
    async with app.run_test(size=MEDIUM) as pilot:
        await pilot.pause()
        view = app.screen.query_one(CardView)

        view.select_tab("examples")

        assert app.focused is app.screen.query_one("#examples-list")


async def test_a_key_right_after_the_tab_key_reaches_the_new_tab(library: Library) -> None:
    clipboard = FakeClipboard()
    app = card_app(library, "tar", clipboard)
    async with app.run_test(size=MEDIUM) as pilot:
        await pilot.press("2", "down", "c")
        await pilot.pause()

        assert clipboard.last == "tar -xf archive.tar.gz"


async def test_the_cursor_skips_the_tldr_label_in_the_examples_tab(library: Library) -> None:
    clipboard = FakeClipboard()
    app = card_app(library, "tar", clipboard)
    async with app.run_test(size=MEDIUM) as pilot:
        await pilot.press("2")
        await pilot.pause()
        shown = app.screen.query_one("#examples-list", ExampleList)
        assert app.focused is shown

        await pilot.press("down", "down", "down")
        await pilot.pause()
        assert shown.highlighted == 4

        await pilot.press("c")
        await pilot.pause()

        assert clipboard.last == "tar -xf target.tar.gz -C dir"
        assert "from tldr-pages" in shown_text(shown)


async def test_enter_copies_the_highlighted_example(library: Library) -> None:
    clipboard = FakeClipboard()
    app = card_app(library, "tar", clipboard)
    async with app.run_test(size=MEDIUM) as pilot:
        await pilot.press("2")
        await pilot.press("down", "enter")
        await pilot.pause()

        assert clipboard.history == ("tar -xf archive.tar.gz",)
        assert status_of(app).message == "copied: tar -xf archive.tar.gz"


async def test_click_on_an_example_copies_it(library: Library) -> None:
    clipboard = FakeClipboard()
    app = card_app(library, "tar", clipboard)
    async with app.run_test(size=MEDIUM) as pilot:
        await pilot.press("2")
        await pilot.pause()

        # each example takes two lines: description and command
        await pilot.click("#examples-list", offset=(2, 3))
        await pilot.pause()

        assert clipboard.history == ("tar -xf archive.tar.gz",)


async def test_click_below_the_list_copies_nothing(library: Library) -> None:
    clipboard = FakeClipboard()
    app = card_app(library, "tar", clipboard)
    async with app.run_test(size=MEDIUM) as pilot:
        await pilot.press("2")
        await pilot.pause()
        shown = app.screen.query_one("#examples-list", ExampleList)
        assert shown.size.height < app.screen.query_one("#examples").size.height

        await pilot.click("#examples", offset=(2, shown.size.height + 1))
        await pilot.pause()

        assert clipboard.history == ()
        assert status_of(app).tone is None


async def test_a_dangerous_example_is_copied_with_a_caution(library: Library) -> None:
    clipboard = FakeClipboard()
    app = card_app(library, "rm", clipboard)
    async with app.run_test(size=MEDIUM) as pilot:
        await pilot.press("2")
        await pilot.press("down", "c")
        await pilot.pause()

        assert clipboard.last == "rm -rf folder"
        status = status_of(app)
        assert status.tone == "caution"
        assert status.message == "copied (danger): rm -rf folder"
        shown = app.screen.query_one("#examples-list", ExampleList)
        assert "[danger] deletes the folder and everything in it, no Trash, no undo" in shown_text(
            shown
        )


async def test_a_repeated_placeholder_copies_the_bare_name_each_time() -> None:
    example = make_example("cp {{x}} {{x}}.bak")
    clipboard = FakeClipboard()
    app = HostApp(lambda: _BareCardScreen(make_card((example,)), clipboard))
    async with app.run_test(size=MEDIUM) as pilot:
        await pilot.pause()

        await pilot.press("c")
        await pilot.pause()

        assert clipboard.last == "cp x x.bak"


async def test_a_long_continued_command_wraps_and_is_copied_whole() -> None:
    cmd = "echo " + "a" * 140 + " \\\n  " + "b" * 140 + " {{name}}"
    example = make_example(cmd)
    clipboard = FakeClipboard()
    app = HostApp(lambda: _BareCardScreen(make_card((example,)), clipboard))
    async with app.run_test(size=MEDIUM) as pilot:
        await pilot.press("2")
        await pilot.pause()
        shown = app.screen.query_one("#examples-list", ExampleList)

        assert to_plain(cmd) in example_prompt(example).plain
        painted = shown_text(shown).replace("\n", "")
        assert painted.count("a") >= 140
        assert painted.count("b") >= 140
        assert shown.size.height > 4

        await pilot.press("c")
        await pilot.pause()

        assert clipboard.last == to_plain(cmd)
        assert "\n" in (clipboard.last or "")
        message = status_of(app).message
        assert "\n" not in message
        assert message.startswith("copied: echo aaa")


async def test_a_failing_clipboard_reports_unavailable_in_red(library: Library) -> None:
    clipboard = FakeClipboard(fail=True)
    app = card_app(library, "tar", clipboard)
    async with app.run_test(size=MEDIUM) as pilot:
        await pilot.pause()

        await pilot.press("c")
        await pilot.pause()

        assert clipboard.history == ()
        status = status_of(app)
        assert status.tone == "error"
        assert status.message == "clipboard unavailable"


async def test_c_on_a_tab_without_examples_shows_a_hint(library: Library) -> None:
    clipboard = FakeClipboard()
    app = card_app(library, "git", clipboard)
    async with app.run_test(size=MEDIUM) as pilot:
        await pilot.press("3")
        await pilot.pause()
        assert view_of(app).selected_example is None

        await pilot.press("c")
        await pilot.pause()

        assert clipboard.history == ()
        status = status_of(app)
        assert status.tone == "hint"
        assert status.message == NO_SELECTION == "no example selected"


async def test_a_command_without_examples_hides_the_lists(library: Library) -> None:
    clipboard = FakeClipboard()
    app = card_app(library, "cat", clipboard)
    async with app.run_test(size=MEDIUM) as pilot:
        await pilot.pause()

        assert app.screen.query_one("#overview-examples").display is False
        assert app.focused is view_of(app)

        assert app.screen.query_one("#examples-list").display is False

        await pilot.press("c")
        await pilot.pause()

        assert clipboard.history == ()
        assert status_of(app).message == "no example selected"


async def test_switching_card_refreshes_both_lists(library: Library) -> None:
    app = card_app(library, "tar", FakeClipboard())
    async with app.run_test(size=MEDIUM) as pilot:
        await pilot.pause()
        view = view_of(app)

        view.show(opened(library, "cat"))
        await pilot.pause()
        assert app.screen.query_one("#overview-examples").display is False
        assert app.screen.query_one("#examples-list", ExampleList).examples == ()

        view.show(opened(library, "rm"))
        await pilot.pause()
        assert app.screen.query_one("#overview-examples").display is True
        assert app.screen.query_one("#examples-list", ExampleList).examples == (
            opened(library, "rm").examples
        )


async def test_the_footer_lists_the_copy_key(library: Library) -> None:
    app = card_app(library, "tar", FakeClipboard())
    async with app.run_test(size=MEDIUM) as pilot:
        await pilot.pause()

        assert "c copy" in app.screen.query_one(FooterBar).render().plain


# --- preview ----------------------------------------------------------------------------------


async def test_c_in_the_preview_copies_the_first_example_and_c_in_the_box_types(
    library: Library,
) -> None:
    clipboard = FakeClipboard()
    app = HostApp(
        lambda: SearchScreen(library, clipboard, debounce=0, status_duration=0),
    )
    async with app.run_test(size=WIDE) as pilot:
        await type_text(pilot, "tar")
        await pilot.press("c")
        await pilot.pause()
        screen = cast(SearchScreen, app.screen)
        assert screen.query_text == "tarc"
        assert clipboard.history == ()

        screen.set_query("tar")
        await pilot.pause()
        screen.query_one("#results").focus()
        await pilot.press("tab")
        await pilot.pause()
        preview = screen.query_one("#preview", CardView)
        focused = app.focused
        assert focused is not None
        assert focused is preview or preview in focused.ancestors

        await pilot.press("c")
        await pilot.pause()

        assert clipboard.last == "tar -czf archive.tar.gz folder"
        assert screen.status.message == "copied: tar -czf archive.tar.gz folder"


async def test_arrows_and_enter_drive_the_preview_examples_when_a_list_has_the_focus(
    library: Library,
) -> None:
    clipboard = FakeClipboard()
    app = HostApp(lambda: SearchScreen(library, clipboard, debounce=0, status_duration=0))
    async with app.run_test(size=WIDE) as pilot:
        await type_text(pilot, "tar")
        await pilot.pause()
        screen = cast(SearchScreen, app.screen)
        preview = screen.query_one("#preview", CardView)
        shown = preview.query_one("#overview-examples", ExampleList)
        shown.focus()
        await pilot.pause()

        await pilot.press("down", "enter")
        await pilot.pause()

        assert clipboard.history == ("tar -xf archive.tar.gz",)
        assert screen.recent == ()

        await pilot.press("2")
        await pilot.pause()
        assert app.focused is shown


async def test_the_preview_does_not_take_the_focus_from_the_search_box(library: Library) -> None:
    app = HostApp(lambda: SearchScreen(library, FakeClipboard(), debounce=0, status_duration=0))
    async with app.run_test(size=WIDE) as pilot:
        await type_text(pilot, "tar")
        await pilot.pause()

        assert app.screen.query_one("#preview").display is True
        assert app.focused is app.screen.query_one("#query")


# --- copy_example -----------------------------------------------------------------------------


def status_app() -> HostApp:
    return HostApp(lambda: _StatusScreen(status_duration=0))


async def test_copy_example_reports_success_caution_and_failure() -> None:
    app = status_app()
    async with app.run_test(size=MEDIUM) as pilot:
        await pilot.pause()
        status = cast(LevaScreen, app.screen).status
        clipboard = FakeClipboard()

        copy_example(clipboard, status, make_example("cp {{a}} {{b}}"))
        assert (status.tone, status.message) == ("success", "copied: cp a b")

        copy_example(clipboard, status, make_example("rm {{a}}", danger="gone for good"))
        assert (status.tone, status.message) == ("caution", "copied (danger): rm a")
        assert clipboard.history == ("cp a b", "rm a")

        clipboard.fail = True
        copy_example(clipboard, status, make_example("pwd"))
        assert (status.tone, status.message) == ("error", "clipboard unavailable")
        assert clipboard.history == ("cp a b", "rm a")


async def test_copy_example_without_an_example_only_hints() -> None:
    app = status_app()
    async with app.run_test(size=MEDIUM) as pilot:
        await pilot.pause()
        status = cast(LevaScreen, app.screen).status
        clipboard = FakeClipboard()

        copy_example(clipboard, status, None)

        assert clipboard.history == ()
        assert (status.tone, status.message) == ("hint", NO_SELECTION)
