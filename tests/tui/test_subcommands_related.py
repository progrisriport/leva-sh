"""Subcommands and Related tabs: rows, opening through the history, the preview and the help."""

from __future__ import annotations

import dataclasses
from typing import cast

from leva.clipboard import FakeClipboard
from leva.library import Library
from leva.model import Section, Subcommand
from leva.tui.screens import CardScreen, LevaScreen
from leva.tui.screens.help import KEY_GROUPS, filter_groups
from leva.tui.theme import STYLE_SECONDARY
from leva.tui.widgets import (
    SUBCOMMAND_NOT_FOUND,
    RelatedList,
    SubcommandList,
    no_entry_message,
    subcommand_prompt,
)
from tests.support.tui import MEDIUM, HostApp
from tests.tui.test_card_screen import card_app, crumb_texts, opened, text_of, view_of


def status_of(app: HostApp) -> LevaScreen:
    return cast(LevaScreen, app.screen)


def focused_id(app: HostApp) -> str | None:
    focused = app.screen.focused
    return None if focused is None else focused.id


# --- units ------------------------------------------------------------------------------------


def test_subcommand_prompt_pads_the_name_and_colours_the_summary() -> None:
    sub = Subcommand("commit", "record staged changes", "git-commit", "hyphen")

    text = subcommand_prompt(sub, 8)

    assert text.plain == "commit    record staged changes"
    spans = [(span.start, span.end, span.style) for span in text.spans]
    assert spans == [(10, 31, STYLE_SECONDARY)]


def test_subcommand_prompt_without_summary_is_the_name_alone() -> None:
    sub = Subcommand("commit", "", None, "probe")

    assert subcommand_prompt(sub, 8).plain.rstrip() == "commit"


def test_no_entry_message_names_the_missing_entry() -> None:
    assert no_entry_message("port") == "no entry for port"


# --- CardScreen: Subcommands ------------------------------------------------------------------


async def test_subcommands_tab_lists_the_subcommands_and_takes_the_focus(library: Library) -> None:
    app = card_app(library, opened(library, "git"))
    async with app.run_test(size=MEDIUM) as pilot:
        await pilot.press("3")
        await pilot.pause()

        shown = app.screen.query_one(SubcommandList)
        assert [sub.name for sub in shown.subcommands] == ["commit", "log", "status"]
        assert app.screen.focused is shown
        assert shown.highlighted_subcommand is not None
        assert shown.highlighted_subcommand.name == "commit"


async def test_enter_on_a_subcommand_with_a_page_opens_that_entry(library: Library) -> None:
    app = card_app(library, opened(library, "git"))
    async with app.run_test(size=MEDIUM) as pilot:
        await pilot.press("3", "enter")
        await pilot.pause()

        card = cast(CardScreen, app.screen).card
        assert card.breadcrumb == ("git", "commit")
        assert card.entry.name == "git-commit"
        assert crumb_texts(app) == ["search", "git", "git commit"]
        assert view_of(app).active_tab == "overview"


async def test_enter_on_a_subcommand_without_a_page_opens_a_synthesized_card(
    library: Library,
) -> None:
    app = card_app(library, opened(library, "git"))
    async with app.run_test(size=MEDIUM) as pilot:
        await pilot.press("3", "down", "down", "enter")
        await pilot.pause()

        card = cast(CardScreen, app.screen).card
        assert card.entry.name == "git"
        assert card.summary == "show the working tree state"
        assert card.sections == ()
        assert text_of(app, "#explain") == "Subcommand of git."
        commands = [example.id for example in card.examples]
        assert commands == ["git-status"]


async def test_back_and_forward_walk_through_opened_subcommands(library: Library) -> None:
    app = card_app(library, opened(library, "git"))
    async with app.run_test(size=MEDIUM) as pilot:
        await pilot.press("3", "enter")
        await pilot.pause()

        await pilot.press("backspace")
        await pilot.pause()
        assert crumb_texts(app) == ["search", "git"]

        await pilot.press("alt+right")
        await pilot.pause()
        assert cast(CardScreen, app.screen).card.breadcrumb == ("git", "commit")


async def test_synthesized_subcommand_carries_the_body_as_description(library: Library) -> None:
    app = card_app(library, opened(library, "diskutil"))
    async with app.run_test(size=MEDIUM) as pilot:
        await pilot.press("3")
        await pilot.pause()
        names = [sub.name for sub in app.screen.query_one(SubcommandList).subcommands]
        await pilot.press(*["down"] * names.index("list"), "enter")
        await pilot.pause()

        card = cast(CardScreen, app.screen).card
        assert card.sections == (
            Section("DESCRIPTION", "Prints every attached disk with its partitions and sizes.", 0),
        )


async def test_click_on_a_subcommand_row_opens_it(library: Library) -> None:
    app = card_app(library, opened(library, "git"))
    async with app.run_test(size=MEDIUM) as pilot:
        await pilot.press("3")
        await pilot.pause()
        await pilot.click(SubcommandList, offset=(2, 1))
        await pilot.pause()

        card = cast(CardScreen, app.screen).card
        assert card.breadcrumb == ("git", "log")
        assert card.entry.name == "git-log"


# --- CardScreen: Related ----------------------------------------------------------------------


async def test_related_tab_opens_a_related_command_and_back_returns(library: Library) -> None:
    app = card_app(library, opened(library, "tar"))
    async with app.run_test(size=MEDIUM) as pilot:
        await pilot.press("4")
        await pilot.pause()
        shown = app.screen.query_one(RelatedList)
        assert shown.names == ("gzip", "zip", "unzip")
        assert app.screen.focused is shown

        await pilot.press("down", "enter")
        await pilot.pause()
        assert crumb_texts(app) == ["search", "tar", "zip"]

        await pilot.press("backspace")
        await pilot.pause()
        assert cast(CardScreen, app.screen).card.entry.name == "tar"


async def test_j_and_k_move_in_the_subcommand_list_like_down_and_up(library: Library) -> None:
    app = card_app(library, opened(library, "git"))
    async with app.run_test(size=MEDIUM) as pilot:
        await pilot.press("3", "j", "j")
        await pilot.pause()
        shown = app.screen.query_one(SubcommandList)
        assert shown.highlighted_subcommand is not None
        assert shown.highlighted_subcommand.name == "status"

        await pilot.press("k")
        await pilot.pause()
        assert shown.highlighted_subcommand.name == "log"


async def test_j_moves_in_the_related_list_like_down(library: Library) -> None:
    app = card_app(library, opened(library, "tar"))
    async with app.run_test(size=MEDIUM) as pilot:
        await pilot.press("4", "j", "enter")
        await pilot.pause()
        assert crumb_texts(app) == ["search", "tar", "zip"]


async def test_related_name_without_an_entry_is_a_hint_and_keeps_the_history(
    library: Library,
) -> None:
    card = dataclasses.replace(opened(library, "tar"), related=("nosuch",))
    app = card_app(library, card)
    async with app.run_test(size=MEDIUM) as pilot:
        trail = len(library.trail())
        await pilot.press("4", "enter")
        await pilot.pause()

        status = status_of(app).status
        assert status.message == "no entry for nosuch"
        assert status.tone == "hint"
        assert cast(CardScreen, app.screen).card is card
        assert len(library.trail()) == trail


async def test_library_failure_on_open_is_reported_and_the_card_stays(library: Library) -> None:
    app = card_app(library, opened(library, "git"))
    async with app.run_test(size=MEDIUM) as pilot:
        await pilot.press("3")
        await pilot.pause()
        library.close()
        await pilot.press("enter")
        await pilot.pause()

        status = status_of(app).status
        assert status.tone == "error"
        assert status.message.startswith("index")
        assert cast(CardScreen, app.screen).card.entry.name == "git"


async def test_unknown_subcommand_is_an_error_and_keeps_the_history(library: Library) -> None:
    card = opened(library, "git")
    app = card_app(library, card)
    async with app.run_test(size=MEDIUM) as pilot:
        trail = len(library.trail())
        shown = app.screen.query_one(SubcommandList)
        ghost = Subcommand("ghost", "", None, "probe")
        shown.post_message(SubcommandList.Opened(shown, ghost))
        await pilot.pause()

        status = status_of(app).status
        assert status.message == SUBCOMMAND_NOT_FOUND
        assert status.tone == "error"
        assert len(library.trail()) == trail


# --- empty tabs, copy, focus regression -------------------------------------------------------


async def test_copy_on_the_subcommands_tab_has_no_example_to_copy(library: Library) -> None:
    clipboard = FakeClipboard()
    app = HostApp(lambda: CardScreen(library, opened(library, "git"), clipboard, status_duration=0))
    async with app.run_test(size=MEDIUM) as pilot:
        await pilot.press("3", "c")
        await pilot.pause()

        status = status_of(app).status
        assert status.message == "no example selected"
        assert status.tone == "hint"
        assert clipboard.history == ()


async def test_example_tabs_keep_their_focus(library: Library) -> None:
    app = card_app(library, opened(library, "tar"))
    async with app.run_test(size=MEDIUM) as pilot:
        await pilot.pause()
        assert focused_id(app) == "overview-examples"

        await pilot.press("2")
        await pilot.pause()
        assert focused_id(app) == "examples-list"


# --- help -------------------------------------------------------------------------------------


def test_help_lists_the_open_row() -> None:
    kept = filter_groups(KEY_GROUPS, "related")

    assert [name for name, _ in kept] == ["card"]
    assert ("Enter", "open the subcommand or related command") in kept[0][1]
