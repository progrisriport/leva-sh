"""Attach the rotating log file to the `leva` logger for the duration of a command."""

from __future__ import annotations

import logging
from collections.abc import Iterator
from contextlib import contextmanager
from logging.handlers import RotatingFileHandler
from pathlib import Path
from typing import Final

LOG_FILE_NAME: Final = "leva.log"
MAX_LOG_BYTES: Final = 1_048_576
LOG_BACKUPS: Final = 3
LOG_FORMAT: Final = "%(asctime)s %(levelname)s %(name)s: %(message)s"


class _QuietFileHandler(RotatingFileHandler):
    """`RotatingFileHandler` that drops a record it cannot write instead of printing the error."""

    def handleError(self, record: logging.LogRecord) -> None:  # noqa: N802 - stdlib hook name
        """Ignore the failure: the stdlib would print a traceback on stderr, over the TUI."""


def _open_handler(log_dir: Path) -> RotatingFileHandler | None:
    """Create `log_dir` and the handler for its log file; None when the directory is unusable."""
    try:
        log_dir.mkdir(parents=True, exist_ok=True)
    except OSError:
        return None
    handler = _QuietFileHandler(
        log_dir / LOG_FILE_NAME,
        maxBytes=MAX_LOG_BYTES,
        backupCount=LOG_BACKUPS,
        encoding="utf-8",
        delay=True,
    )
    handler.setFormatter(logging.Formatter(LOG_FORMAT))
    return handler


@contextmanager
def log_to_file(log_dir: Path) -> Iterator[Path | None]:
    """Log the `leva` logger tree to `log_dir/leva.log` while the block runs.

    The handler rotates at `MAX_LOG_BYTES` and keeps `LOG_BACKUPS` files. The `leva` logger is
    set to DEBUG with `propagate=False` inside the block; its previous level, propagate flag and
    handlers are restored afterwards and the handler is removed and closed even when the block
    raises. Nothing is ever logged to stdout or stderr: when `log_dir` cannot be created a
    `NullHandler` takes the records, because a record that finds no handler is printed on stderr
    by the stdlib's last-resort handler.

    Args:
        log_dir: Directory of the log file; created when missing.

    Yields:
        The log file path, or None when `log_dir` cannot be created (the block still runs).
    """
    file_handler = _open_handler(log_dir)
    handler: logging.Handler = logging.NullHandler() if file_handler is None else file_handler
    logger = logging.getLogger("leva")
    level, propagate = logger.level, logger.propagate
    logger.addHandler(handler)
    logger.setLevel(logging.DEBUG)
    logger.propagate = False
    try:
        yield None if file_handler is None else log_dir / LOG_FILE_NAME
    finally:
        logger.removeHandler(handler)
        logger.setLevel(level)
        logger.propagate = propagate
        handler.close()
