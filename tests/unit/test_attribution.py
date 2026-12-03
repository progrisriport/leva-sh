"""The bundled attribution matches the vendored tldr snapshot (T-7.2, D-017, D-057)."""

from __future__ import annotations

import json
from pathlib import Path

from leva.content import attribution_text, default_root

REPO = Path(__file__).resolve().parents[2]


def source_record() -> dict[str, object]:
    record = json.loads((default_root() / "tldr" / "SOURCE.json").read_text(encoding="utf-8"))
    assert isinstance(record, dict)
    return record


def test_attribution_names_tldr_pages_and_its_licence() -> None:
    text = attribution_text()

    assert "tldr-pages" in text
    assert "https://github.com/tldr-pages/tldr" in text
    assert "https://creativecommons.org/licenses/by/4.0/" in text


def test_attribution_names_the_vendored_tag_and_sha256() -> None:
    record = source_record()
    text = attribution_text()

    assert f"`{record['tag']}`" in text
    assert str(record["sha256"]) in text


def test_attribution_lists_the_changes_made_to_the_pages() -> None:
    text = attribution_text()

    assert "Changes" in text
    assert "{{[-x|--long]}}" in text
    assert "[c]reate" in text


def test_source_record_says_cc_by_and_the_licence_file_is_bundled() -> None:
    record = source_record()

    assert record["license"] == "CC-BY-4.0"
    licence = (default_root() / "tldr" / "LICENSE.md").read_text(encoding="utf-8")
    assert "Creative Commons Attribution 4.0 International" in licence


def test_notice_names_the_vendored_tag_and_sha256() -> None:
    record = source_record()
    notice = (REPO / "NOTICE.md").read_text(encoding="utf-8")

    assert f"`{record['tag']}`" in notice
    assert str(record["sha256"]) in notice
