"""Live check: every bundled curated example verifies on this Mac (T-7.4, D-016)."""

from __future__ import annotations

from collections.abc import Iterator
from pathlib import Path
from typing import TYPE_CHECKING

import pytest

from leva.content import CuratedYamlProvider, ExampleSpec, default_root
from leva.repo import Repository
from leva.store import open_readonly
from leva.verify import Verifier, curated_jobs

if TYPE_CHECKING:
    # pytest loads conftest itself; importing it at runtime would execute it a second time.
    from tests.live.conftest import LiveIndex

JOBS = curated_jobs(CuratedYamlProvider(default_root()).load())


@pytest.fixture(scope="module")
def repo(real_index: LiveIndex) -> Iterator[Repository]:
    repository = Repository(open_readonly(real_index.path))
    yield repository
    repository.close()


@pytest.mark.parametrize(("command", "spec"), JOBS, ids=[spec.id for _, spec in JOBS])
def test_curated_example_verifies(
    repo: Repository, tmp_path: Path, command: str, spec: ExampleSpec
) -> None:
    result = Verifier(repo, workdir=tmp_path).verify(command, spec)

    assert result.status != "fail", f"{spec.id}: {result.detail}"
