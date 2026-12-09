"""Composition root: parse arguments, wire dependencies, run the app, headless rebuild, doctor."""

from __future__ import annotations

from leva.cli._main import main
from leva.cli._runtime import Runtime
from leva.cli._wiring import make_builder

__all__ = ["Runtime", "main", "make_builder"]
