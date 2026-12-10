"""ManualView: the Manual tab shows the man page sections lazily, with jumps and scrolling."""

from __future__ import annotations

from textual import events

from leva.clipboard import FakeClipboard
from leva.library import Card, Library
from leva.model import Section
from leva.tui.screens import CardScreen, SearchScreen
from leva.tui.screens.help import KEY_GROUPS, filter_groups
from leva.tui.theme import STYLE_ACCENT
from leva.tui.widgets import (
    NO_MANUAL,
    CardView,
    FooterBar,
    HeaderBox,
    ManualView,
    ResultList,
    manual_lines,
)
from tests.support.tui import MEDIUM, WIDE, HostApp


def opened(library: Library, name: str) -> Card:
    card = library.open(name)
    assert card is not None
    return card


def card_app(library: Library, card: Card) -> HostApp:
    return HostApp(lambda: CardScreen(library, card, FakeClipboard(), status_duration=0))


def view_of(app: HostApp) -> CardView:
    return app.screen.query_one(CardView)


def manual_of(app: HostApp) -> ManualView:
    return app.screen.query_one(ManualView)


# --- manual_lines -----------------------------------------------------------------------------


def test_manual_lines_puts_a_heading_line_before_each_body_and_a_blank_between_sections() -> None:
    sections = [Section("NAME", "ls - list", 0), Section("DESCRIPTION", "a\n\n\tb", 1)]

    lines, headings = manual_lines(sections)

    assert [line.plain for line in lines] == [
        "NAME",
        "ls - list",
        "",
        "DESCRIPTION",
        "a",
        "",
        "        b",
    ]
    assert headings == (0, 3)
    assert all(lines[index].style == STYLE_ACCENT for index in headings)
    assert all(not lines[index].style for index in (1, 2, 4, 5, 6))


def test_manual_lines_gives_the_heading_alone_for_an_empty_body() -> None:
    lines, headings = manual_lines([Section("  NAME  ", "", 0)])

    assert [line.plain for line in lines] == ["NAME"]
    assert headings == (0,)


def test_manual_lines_of_no_sections_is_empty() -> None:
    assert manual_lines([]) == ([], ())


# --- lazy loading -----------------------------------------------------------------------------


async def test_manual_is_built_only_when_the_tab_is_shown(library: Library) -> None:
    card = opened(library, "find")
    app = card_app(library, card)
    async with app.run_test(size=MEDIUM) as pilot:
        await pilot.pause()
        assert manual_of(app).loaded is False
        await pilot.press("2")
        await pilot.pause()
        assert manual_of(app).loaded is False

        await pilot.press("5")
        await pilot.pause()

        assert manual_of(app).loaded is True
        assert manual_of(app).line_count == len(manual_lines(card.sections)[0])


async def test_preview_never_builds_the_manual(library: Library) -> None:
    app = HostApp(lambda: SearchScreen(library, FakeClipboard(), query="find", status_duration=0))
    async with app.run_test(size=WIDE) as pilot:
        await pilot.pause()

        preview = app.screen.query_one("#preview", CardView)
        assert preview.card is not None
        assert preview.query_one(ManualView).loaded is False


async def test_preview_manual_keeps_the_scroll_keys_from_the_result_list(library: Library) -> None:
    app = HostApp(lambda: SearchScreen(library, FakeClipboard(), query="find", status_duration=0))
    async with app.run_test(size=WIDE) as pilot:
        await pilot.pause()
        results = app.screen.query_one("#results", ResultList)
        before = results.highlighted_result
        preview = app.screen.query_one("#preview", CardView)
        preview.select_tab("manual")
        await pilot.pause()
        manual = preview.query_one(ManualView)
        manual.focus()

        await pilot.press("down")
        await pilot.pause()

        assert manual.scroll_y == 1
        assert results.highlighted_result == before
        assert preview.active_tab == "manual"


async def test_a_new_card_starts_unloaded_and_at_the_top(library: Library) -> None:
    find = opened(library, "find")
    tar = opened(library, "tar")
    app = card_app(library, find)
    async with app.run_test(size=MEDIUM) as pilot:
        await pilot.pause()
        await pilot.press("5", "end")
        await pilot.pause()
        assert manual_of(app).scroll_y > 0

        view_of(app).show(tar)
        await pilot.pause()
        assert manual_of(app).loaded is False

        await pilot.press("5")
        await pilot.pause()
        assert manual_of(app).loaded is True
        assert manual_of(app).scroll_y == 0
        assert manual_of(app).line_count == len(manual_lines(tar.sections)[0])


# --- focus and tab keys -----------------------------------------------------------------------


async def test_manual_takes_the_focus_and_plain_arrows_still_switch_tabs(library: Library) -> None:
    app = card_app(library, opened(library, "find"))
    async with app.run_test(size=MEDIUM) as pilot:
        await pilot.pause()
        await pilot.press("5")
        await pilot.pause()
        assert app.focused is manual_of(app)

        await pilot.press("left")
        await pilot.pause()
        assert view_of(app).active_tab == "related"

        await pilot.press("5")
        await pilot.pause()
        await pilot.press("right")
        await pilot.pause()
        assert view_of(app).active_tab == "overview"
        assert manual_of(app).scroll_x == 0


# --- rendering --------------------------------------------------------------------------------


async def test_headings_are_accent_and_body_lines_are_not(library: Library) -> None:
    app = card_app(library, opened(library, "find"))
    async with app.run_test(size=MEDIUM) as pilot:
        await pilot.press("5")
        await pilot.pause()
        manual = manual_of(app)

        heading = manual.render_line(manual.headings[0])
        body = manual.render_line(manual.headings[0] + 1)

        assert heading.text.startswith("NAME")
        assert all(
            segment.style is not None and segment.style.color == STYLE_ACCENT.color
            for segment in heading
            if segment.text.strip()
        )
        assert all(
            segment.style is None or segment.style.color != STYLE_ACCENT.color
            for segment in body
            if segment.text.strip()
        )


async def test_lines_are_never_wrapped_and_scroll_sideways_with_shift_arrows(
    library: Library,
) -> None:
    card = opened(library, "find")
    lines, _ = manual_lines(card.sections)
    widest = max(line.cell_len for line in lines)
    app = card_app(library, card)
    async with app.run_test(size=MEDIUM) as pilot:
        await pilot.press("5")
        await pilot.pause()
        manual = manual_of(app)
        assert widest > 80
        assert manual.virtual_size.width == widest
        assert manual.line_count == len(lines)
        assert all(manual.render_line(y).cell_length <= manual.size.width for y in range(30))

        await pilot.press("shift+right")
        await pilot.pause()
        assert manual.scroll_x > 0

        await pilot.press("shift+left")
        await pilot.pause()
        assert manual.scroll_x == 0


# --- section jumps ----------------------------------------------------------------------------


async def test_brackets_jump_between_sections(library: Library) -> None:
    app = card_app(library, opened(library, "find"))
    async with app.run_test(size=MEDIUM) as pilot:
        await pilot.press("5")
        await pilot.pause()
        manual = manual_of(app)
        headings = manual.headings
        assert len(headings) == 4

        def reachable(index: int) -> int:
            return min(headings[index], manual.max_scroll_y)

        await pilot.press("right_square_bracket")
        await pilot.pause()
        assert manual.scroll_y == reachable(1)

        await pilot.press("right_square_bracket")
        await pilot.pause()
        assert manual.scroll_y == reachable(2)

        await pilot.press("left_square_bracket")
        await pilot.pause()
        assert manual.scroll_y == reachable(1)

        await pilot.press("left_square_bracket", "left_square_bracket")
        await pilot.pause()
        assert manual.scroll_y == 0


async def test_next_section_stays_after_the_last_heading(library: Library) -> None:
    app = card_app(library, opened(library, "tar"))
    async with app.run_test(size=MEDIUM) as pilot:
        await pilot.press("5")
        await pilot.pause()
        manual = manual_of(app)
        manual.scroll_to(y=manual.headings[-1], animate=False)
        await pilot.pause()
        before = manual.scroll_y

        await pilot.press("right_square_bracket")
        await pilot.pause()

        assert manual.scroll_y == before


# --- scroll keys ------------------------------------------------------------------------------


async def test_keys_scroll_the_page(library: Library) -> None:
    app = card_app(library, opened(library, "find"))
    async with app.run_test(size=MEDIUM) as pilot:
        await pilot.press("5")
        await pilot.pause()
        manual = manual_of(app)
        assert manual.max_scroll_y > 3

        await pilot.press("down")
        await pilot.pause()
        assert manual.scroll_y == 1

        await pilot.press("end")
        await pilot.pause()
        assert manual.scroll_y == manual.max_scroll_y

        await pilot.press("home")
        await pilot.pause()
        assert manual.scroll_y == 0

        await pilot.press("pagedown")
        await pilot.pause()
        assert manual.scroll_y > 1


async def test_mouse_wheel_scrolls_the_page(library: Library) -> None:
    app = card_app(library, opened(library, "find"))
    async with app.run_test(size=MEDIUM) as pilot:
        await pilot.press("5")
        await pilot.pause()
        manual = manual_of(app)

        manual.post_message(
            events.MouseScrollDown(
                manual, 5, 5, 0, 0, 0, False, False, False, screen_x=5, screen_y=5
            )
        )
        await pilot.pause()

        assert manual.scroll_y > 0


# --- empty and synthesized cards --------------------------------------------------------------


async def test_card_without_sections_shows_the_empty_text(library: Library) -> None:
    app = card_app(library, opened(library, "bat"))
    async with app.run_test(size=MEDIUM) as pilot:
        await pilot.pause()
        await pilot.press("5")
        await pilot.pause()

        empty = app.screen.query_one("#no-manual")
        assert empty.display is True
        assert str(empty.content) == NO_MANUAL
        assert manual_of(app).display is False
        assert app.focused is view_of(app)

        await pilot.press("left_square_bracket", "right_square_bracket")
        await pilot.pause()
        assert view_of(app).active_tab == "manual"


async def test_manual_is_hidden_and_the_empty_text_gone_when_there_are_sections(
    library: Library,
) -> None:
    app = card_app(library, opened(library, "tar"))
    async with app.run_test(size=MEDIUM) as pilot:
        await pilot.press("5")
        await pilot.pause()

        assert manual_of(app).display is True
        assert app.screen.query_one("#no-manual").display is False


async def test_synthesized_subcommand_card_shows_its_description_section(
    library: Library,
) -> None:
    app = card_app(library, opened(library, "diskutil list"))
    async with app.run_test(size=MEDIUM) as pilot:
        await pilot.pause()
        await pilot.press("5")
        await pilot.pause()

        manual = manual_of(app)
        assert manual.render_line(0).text.startswith("DESCRIPTION")


async def test_synthesized_subcommand_without_body_shows_the_empty_text(
    library: Library,
) -> None:
    app = card_app(library, opened(library, "git status"))
    async with app.run_test(size=MEDIUM) as pilot:
        await pilot.pause()
        await pilot.press("5")
        await pilot.pause()

        assert app.screen.query_one("#no-manual").display is True
        assert manual_of(app).display is False


# --- chrome and help --------------------------------------------------------------------------


async def test_footer_lists_the_section_keys_and_the_screen_keeps_its_chrome(
    library: Library,
) -> None:
    app = card_app(library, opened(library, "find"))
    async with app.run_test(size=MEDIUM) as pilot:
        await pilot.press("5")
        await pilot.pause()

        assert "[ ] section" in app.screen.query_one(FooterBar).render().plain
        assert len(app.screen.query(HeaderBox)) == 1
        assert len(app.screen.query(FooterBar)) == 1


def test_help_documents_the_manual_keys() -> None:
    groups = dict(filter_groups(KEY_GROUPS, "section"))

    assert "manual" in groups
    assert ("[ ]", "previous, next section") in groups["manual"]


async def test_manual_scrollbars_are_one_cell_thick(library: Library) -> None:
    app = card_app(library, opened(library, "git"))
    async with app.run_test(size=MEDIUM) as pilot:
        await pilot.press("5")
        await pilot.pause()
        manual = manual_of(app)
        assert manual.styles.scrollbar_size_horizontal == 1
        assert manual.styles.scrollbar_size_vertical == 1
