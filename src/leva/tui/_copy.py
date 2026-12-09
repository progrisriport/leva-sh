"""Copy an example to the clipboard and report the outcome on the status line."""

from __future__ import annotations

from typing import Final

from leva.clipboard import Clipboard
from leva.model import ClipboardError, Example
from leva.placeholders import to_plain
from leva.tui.widgets import StatusLine

NO_SELECTION: Final = "no example selected"


def copy_example(clipboard: Clipboard, status: StatusLine, example: Example | None) -> None:
    """Copy the plain command of `example` and report the outcome on one status line.

    Args:
        clipboard: Where the text goes.
        status: Line that shows the outcome.
        example: The example to copy, or None when nothing is selected (a hint, no copy).

    A dangerous example is copied all the same and confirmed in the caution tone.
    """
    if example is None:
        status.hint(NO_SELECTION)
        return
    text = to_plain(example.cmd)
    try:
        clipboard.copy(text)
    except ClipboardError as exc:
        status.report(exc)
        return
    if example.danger is None:
        status.success(f"copied: {text}")
    else:
        status.caution(f"copied (danger): {text}")
