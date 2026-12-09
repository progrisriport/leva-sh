"""Subcommands and Related tabs: rows, opening through the history, the preview and the help."""

from __future__ import annotations

import dataclasses
from typing import cast

import pytest
from textual.widgets import Static

from leva.clipboard import FakeClipboard
from leva.library import Library
from leva.model import Section, Subcommand
from leva.tui.messages import OpenCard
from leva.tui.screens import CardScreen, LevaScreen, SearchScreen
from leva.tui.screens.help import KEY_GROUPS, filter_groups
from leva.tui.screens.search import ENTRY_NOT_FOUND
from leva.tui.theme import STYLE_SECONDARY
from leva.tui.widgets import (
    NO_RELATED,
    NO_SUBCOMMANDS,
    SUBCOMMAND_NOT_FOUND,
    CardView,
    RelatedList,
    ResultList,
    SubcommandList,
    crumb_labels,
    no_entry_message,
    subcommand_prompt,
)
from tests.support.tui import MEDIUM, WIDE, HostApp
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
        assert app.screen.query_one("#no-subcommands").display is False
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
        assert text_of(app, "#explain") == "Subcommand of git. See Manual (5)."
        commands = [example.id for example in card.examples]
        assert commands == ["git-status"]
        await pilot.press("3")
        await pilot.pause()
        assert str(app.screen.query_one("#no-subcommands", Static).content) == NO_SUBCOMMANDS
        assert app.screen.query_one("#no-subcommands").display is True
        await pilot.press("4")
        await pilot.pause()
        assert str(app.screen.query_one("#no-related", Static).content) == NO_RELATED
        assert app.screen.query_one("#no-related").display is True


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


async def test_empty_tabs_show_their_texts_and_the_view_takes_the_focus(library: Library) -> None:
    app = card_app(library, opened(library, "cat"))
    async with app.run_test(size=MEDIUM) as pilot:
        await pilot.press("3")
        await pilot.pause()
        assert app.screen.query_one(SubcommandList).display is False
        assert app.screen.query_one("#no-subcommands").display is True
        assert app.screen.focused is view_of(app)

        await pilot.press("4")
        await pilot.pause()
        assert app.screen.query_one(RelatedList).display is False
        assert app.screen.query_one("#no-related").display is True
        assert app.screen.focused is view_of(app)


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


# --- SearchScreen preview ---------------------------------------------------------------------


def search_app(library: Library, query: str) -> HostApp:
    return HostApp(
        lambda: SearchScreen(library, FakeClipboard(), query=query, debounce=0, status_duration=0)
    )


async def test_enter_in_the_preview_subcommands_opens_the_subcommand(library: Library) -> None:
    app = search_app(library, "git")
    async with app.run_test(size=WIDE) as pilot:
        await pilot.pause()
        screen = cast(SearchScreen, app.screen)
        highlighted = screen.query_one("#results", ResultList).highlighted_result
        assert highlighted is not None
        assert highlighted.name == "git"

        preview = screen.query_one("#preview", CardView)
        preview.select_tab("subcommands")
        await pilot.pause()
        preview.query_one(SubcommandList).focus()
        await pilot.press("enter")
        await pilot.pause()

        posted = app.messages_of(OpenCard)
        assert len(posted) == 1
        assert posted[0].card.breadcrumb == ("git", "commit")
        assert crumb_labels(library.trail()) == ["search", "git", "git commit"]
        assert screen.recent[0].name == "git"


async def test_enter_in_the_preview_related_opens_the_related_command(library: Library) -> None:
    app = search_app(library, "tar")
    async with app.run_test(size=WIDE) as pilot:
        await pilot.pause()
        screen = cast(SearchScreen, app.screen)
        preview = screen.query_one("#preview", CardView)
        preview.select_tab("related")
        await pilot.pause()
        preview.query_one(RelatedList).focus()
        await pilot.press("down", "enter")
        await pilot.pause()

        posted = app.messages_of(OpenCard)
        assert len(posted) == 1
        assert posted[0].card.breadcrumb == ("zip",)
        assert crumb_labels(library.trail()) == ["search", "tar", "zip"]


async def test_unknown_related_name_from_the_preview_is_a_hint_without_opening(
    library: Library,
) -> None:
    app = search_app(library, "tar")
    async with app.run_test(size=WIDE) as pilot:
        await pilot.pause()
        screen = cast(SearchScreen, app.screen)
        shown = screen.query_one("#preview", CardView).query_one(RelatedList)
        shown.post_message(RelatedList.Opened(shown, "nosuch"))
        await pilot.pause()

        assert screen.status.message == "no entry for nosuch"
        assert screen.status.tone == "hint"
        assert app.messages_of(OpenCard) == []


async def test_unknown_subcommand_from_the_preview_is_an_error_without_opening(
    library: Library,
) -> None:
    app = search_app(library, "git")
    async with app.run_test(size=WIDE) as pilot:
        await pilot.pause()
        screen = cast(SearchScreen, app.screen)
        shown = screen.query_one("#preview", CardView).query_one(SubcommandList)
        shown.post_message(SubcommandList.Opened(shown, Subcommand("ghost", "", None, "probe")))
        await pilot.pause()

        assert screen.status.message == SUBCOMMAND_NOT_FOUND
        assert screen.status.tone == "error"
        assert app.messages_of(OpenCard) == []


async def test_library_failure_from_the_preview_is_reported(library: Library) -> None:
    app = search_app(library, "tar")
    async with app.run_test(size=WIDE) as pilot:
        await pilot.pause()
        screen = cast(SearchScreen, app.screen)
        shown = screen.query_one("#preview", CardView).query_one(RelatedList)
        library.close()
        shown.post_message(RelatedList.Opened(shown, "zip"))
        await pilot.pause()

        assert screen.status.tone == "error"
        assert app.messages_of(OpenCard) == []


async def test_previewed_entry_gone_on_open_is_an_error_without_opening(
    library: Library, monkeypatch: pytest.MonkeyPatch
) -> None:
    app = search_app(library, "tar")
    async with app.run_test(size=WIDE) as pilot:
        await pilot.pause()
        screen = cast(SearchScreen, app.screen)
        shown = screen.query_one("#preview", CardView).query_one(RelatedList)
        monkeypatch.setattr(library, "open_result", lambda _entry_id: None)
        shown.post_message(RelatedList.Opened(shown, "zip"))
        await pilot.pause()

        assert screen.status.message == ENTRY_NOT_FOUND
        assert screen.status.tone == "error"
        assert screen.recent == ()
        assert app.messages_of(OpenCard) == []


async def test_event_without_a_highlighted_result_is_ignored(library: Library) -> None:
    app = search_app(library, "")
    async with app.run_test(size=WIDE) as pilot:
        await pilot.pause()
        screen = cast(SearchScreen, app.screen)
        shown = screen.query_one("#preview", CardView).query_one(RelatedList)
        shown.post_message(RelatedList.Opened(shown, "zip"))
        await pilot.pause()

        assert screen.status.message == ""
        assert app.messages_of(OpenCard) == []


# --- help -------------------------------------------------------------------------------------


def test_help_lists_the_open_row() -> None:
    kept = filter_groups(KEY_GROUPS, "related")

    assert [name for name, _ in kept] == ["card"]
    assert ("Enter", "open the subcommand or related command") in kept[0][1]
