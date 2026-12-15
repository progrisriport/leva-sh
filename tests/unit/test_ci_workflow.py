"""The CI workflow parses, runs only by hand (D-023) and calls commands that exist (T-11.4)."""

from __future__ import annotations

import re
from pathlib import Path
from typing import Any, Final

import pytest
import yaml

REPO: Final = Path(__file__).resolve().parents[2]
TRIGGER: Final = True  # YAML 1.1 reads the key `on` as a boolean


@pytest.fixture(scope="module")
def workflow() -> dict[Any, Any]:
    text = (REPO / ".github" / "workflows" / "ci.yml").read_text(encoding="utf-8")
    loaded = yaml.safe_load(text)
    assert isinstance(loaded, dict)
    return loaded


def commands(job: dict[str, Any]) -> list[str]:
    return [step["run"] for step in job["steps"] if "run" in step]


def test_workflow_runs_only_by_hand_and_only_reads(workflow: dict[Any, Any]) -> None:
    assert workflow[TRIGGER] == "workflow_dispatch"
    assert workflow["permissions"] == {"contents": "read"}


def test_tests_run_on_both_systems_and_the_live_suite_on_macos(workflow: dict[Any, Any]) -> None:
    jobs = workflow["jobs"]
    assert jobs["test"]["strategy"]["matrix"] == {
        "os": ["ubuntu-latest", "macos-latest"],
        "python": ["3.11", "3.13"],
    }
    assert jobs["live"]["runs-on"] == "macos-latest"
    assert "make live" in commands(jobs["live"])
    assert {"make lint", "make type", "make arch"} <= set(commands(jobs["static"]))


def test_every_make_target_of_the_workflow_exists(workflow: dict[Any, Any]) -> None:
    makefile = (REPO / "Makefile").read_text(encoding="utf-8")
    targets = set(re.findall(r"^([a-z0-9]+):", makefile, re.MULTILINE))
    used = {
        command.removeprefix("make ")
        for job in workflow["jobs"].values()
        for command in commands(job)
        if command.startswith("make ")
    }
    assert used == {"lint", "type", "arch", "test", "live"}
    assert used <= targets


def test_py311_target_uses_its_own_environment() -> None:
    makefile = (REPO / "Makefile").read_text(encoding="utf-8")
    recipe = "UV_PROJECT_ENVIRONMENT=.venv-py311 $(UV) run --python 3.11 pytest -q"
    assert f"py311:\n\t{recipe}\n" in makefile
