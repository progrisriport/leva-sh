"""Tests for `tools/build_index.py` (T-7.4, D-060): the headless dev build behind `make verify`."""

from __future__ import annotations

from collections.abc import Mapping
from pathlib import Path

import pytest

from leva.ingest import BuildReport, ProgressSink, Staleness
from leva.model import IngestError
from tools.build_index import Builder, main

REPORT = BuildReport(
    entries=12,
    man_pages=9,
    skipped=(("vidio2(1)", "stub target missing"), ("zz", "curated command not installed")),
    curated=3,
    seconds=1.26,
    digest="abc",
)


class FakeBuilder:
    def __init__(
        self,
        staleness: Staleness,
        *,
        error: IngestError | None = None,
        warnings: tuple[str, ...] = (),
    ) -> None:
        self.state = staleness
        self.error = error
        self.warnings = warnings
        self.built: list[Path] = []
        self.checked: list[Path] = []

    def staleness(self, index_db: Path) -> Staleness:
        self.checked.append(index_db)
        return self.state

    def build(self, target: Path, progress: ProgressSink) -> BuildReport:
        self.built.append(target)
        progress.phase("scan", None)
        progress.advance(2)
        for message in self.warnings:
            progress.warn(message)
        if self.error is not None:
            raise self.error
        return REPORT


def run(
    fake: FakeBuilder, capsys: pytest.CaptureFixture[str], *args: str
) -> tuple[int, str, list[str]]:
    def factory(env: Mapping[str, str]) -> Builder:
        assert env == {}
        return fake

    code = main(list(args), env={}, builder_factory=factory)
    captured = capsys.readouterr()
    return code, captured.out, captured.err.splitlines()


def test_fresh_index_is_not_rebuilt(capsys: pytest.CaptureFixture[str], tmp_path: Path) -> None:
    fake = FakeBuilder(Staleness.FRESH)
    out = tmp_path / "index.db"

    code, stdout, err = run(fake, capsys, "--out", str(out))

    assert (code, stdout, err) == (0, "", [f"index fresh: {out}"])
    assert fake.built == []
    assert fake.checked == [out]


@pytest.mark.parametrize(
    "state", [Staleness.MISSING, Staleness.VERSION_CHANGED, Staleness.SYSTEM_CHANGED]
)
def test_stale_index_is_built(
    capsys: pytest.CaptureFixture[str], tmp_path: Path, state: Staleness
) -> None:
    fake = FakeBuilder(state)
    out = tmp_path / "index.db"

    code, stdout, err = run(fake, capsys, "--out", str(out))

    assert (code, stdout) == (0, "")
    assert fake.built == [out]
    assert err == [
        "skipped vidio2(1): stub target missing",
        "skipped zz: curated command not installed",
        f"built {out}: 12 entries, 3 curated, 2 skipped in 1.3s",
    ]


def test_force_builds_a_fresh_index(capsys: pytest.CaptureFixture[str], tmp_path: Path) -> None:
    fake = FakeBuilder(Staleness.FRESH)

    code, _, err = run(fake, capsys, "--out", str(tmp_path / "index.db"), "--force")

    assert code == 0
    assert len(fake.built) == 1
    assert err[-1].startswith("built ")


def test_progress_prints_only_warnings(capsys: pytest.CaptureFixture[str], tmp_path: Path) -> None:
    fake = FakeBuilder(Staleness.MISSING, warnings=("probe failed: git",))

    _, stdout, err = run(fake, capsys, "--out", str(tmp_path / "index.db"))

    assert stdout == ""
    assert err[0] == "warning: probe failed: git"
    assert [line for line in err if line.startswith("warning:")] == ["warning: probe failed: git"]
    assert len(err) == 4


def test_a_build_error_is_reported(capsys: pytest.CaptureFixture[str], tmp_path: Path) -> None:
    fake = FakeBuilder(Staleness.MISSING, error=IngestError("x", hint="y"))

    code, stdout, err = run(fake, capsys, "--out", str(tmp_path / "index.db"))

    assert (code, stdout, err) == (1, "", ["error: x", "hint: y"])


def test_an_error_without_a_hint_prints_one_line(
    capsys: pytest.CaptureFixture[str], tmp_path: Path
) -> None:
    fake = FakeBuilder(Staleness.MISSING, error=IngestError("x"))

    code, _, err = run(fake, capsys, "--out", str(tmp_path / "index.db"))

    assert (code, err) == (1, ["error: x"])


def test_a_wiring_error_is_reported(capsys: pytest.CaptureFixture[str], tmp_path: Path) -> None:
    # `make_builder` runs `manpath` and `sw_vers`, which raise `IngestError` when they fail.
    def factory(env: Mapping[str, str]) -> Builder:
        raise IngestError("manpath failed", hint="check MANPATH")

    code = main(["--out", str(tmp_path / "index.db")], env={}, builder_factory=factory)

    assert code == 1
    assert capsys.readouterr().err.splitlines() == ["error: manpath failed", "hint: check MANPATH"]


def test_out_is_required() -> None:
    with pytest.raises(SystemExit) as caught:
        main([], env={})

    assert caught.value.code == 2
