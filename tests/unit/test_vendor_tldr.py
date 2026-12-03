"""Tests for `tools/vendor_tldr.py` (T-7.2, D-017, D-057, D-058): synthetic zips, no network."""

from __future__ import annotations

import hashlib
import io
import json
import zipfile
from datetime import date
from pathlib import Path

import pytest

from leva.content import TldrSnapshotProvider
from tools.vendor_tldr import (
    CONVERTER_REVISION,
    SUMS_ASSET,
    ZIP_ASSET,
    Page,
    VendorError,
    check_sha256,
    convert,
    find_assets,
    main,
    normalise_command,
    parse_page,
    release_url,
    strip_mnemonics,
    vendor,
)

TAR_PAGE = """# tar

> Archiving utility.
> Often combined with `gzip`.
> More information: <https://example.invalid/tar>.

- [c]reate an archive and write it to a [f]ile:

`tar cf {{path/to/target.tar}} {{path/to/file}}`

- E[x]tract an archive into a directory:

`tar xf {{path/to/source.tar}} {{[-C|--directory]}} {{path/to/directory}}`
"""

LS_COMMON = """# ls

> List directory contents.

- List files:

`ls`
"""

LS_OSX = """# ls

> List directory contents on macOS.
> More information: <https://example.invalid/ls>.

- List [a]ll files, one per line:

`ls {{[-1a|--one --all]}}`
"""

LICENSE = (
    "This work is licensed under the Creative Commons Attribution 4.0 International License.\n"
)
TODAY = date(2026, 12, 3)
TAG = "v2.3"
ZIP_URL = f"https://example.invalid/download/{TAG}/{ZIP_ASSET}"
SUMS_URL = f"https://example.invalid/download/{TAG}/{SUMS_ASSET}"
UPDATED_AT = "2026-12-03T10:28:28Z"


def make_zip(files: dict[str, str]) -> bytes:
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w") as archive:
        for name in sorted(files):
            archive.writestr(name, files[name])
    return buffer.getvalue()


def default_files() -> dict[str, str]:
    return {
        "LICENSE.md": LICENSE,
        "common/tar.md": TAR_PAGE,
        "common/ls.md": LS_COMMON,
        "osx/ls.md": LS_OSX,
        "linux/apt.md": "# apt\n\n> Linux only.\n",
        "windows/dir.md": "# dir\n\n> Windows only.\n",
    }


def release_json(**overrides: object) -> bytes:
    assets = [
        {"name": "tldr-pages.zip", "browser_download_url": "x", "updated_at": "y"},
        {"name": ZIP_ASSET, "browser_download_url": ZIP_URL, "updated_at": UPDATED_AT},
        {"name": SUMS_ASSET, "browser_download_url": SUMS_URL, "updated_at": UPDATED_AT},
    ]
    body: dict[str, object] = {"tag_name": TAG, "assets": assets}
    body.update(overrides)
    return json.dumps(body).encode()


class FakeFetch:
    """Serve fixed bytes per URL and record the URLs asked for."""

    def __init__(self, responses: dict[str, bytes]) -> None:
        self.responses = responses
        self.urls: list[str] = []

    def __call__(self, url: str) -> bytes:
        self.urls.append(url)
        if url not in self.responses:
            raise VendorError(f"cannot download {url}")
        return self.responses[url]


def fetch_for(zip_bytes: bytes, sums: str | None = None) -> FakeFetch:
    digest = hashlib.sha256(zip_bytes).hexdigest()
    if sums is None:
        sums = f"{'0' * 64}  tldr-pages.zip\n{digest}  {ZIP_ASSET}\n"
    return FakeFetch(
        {release_url(TAG): release_json(), ZIP_URL: zip_bytes, SUMS_URL: sums.encode()}
    )


def read_lines(path: Path) -> list[dict[str, object]]:
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines()]


# --- normalise_command / strip_mnemonics ------------------------------------------------------


@pytest.mark.parametrize(
    ("cmd", "expected"),
    [
        ("tar xf {{a}} {{[-C|--directory]}} {{b}}", "tar xf {{a}} -C {{b}}"),
        ("ls {{[-1a|--one --all]}}", "ls -1a"),
        ("kubectl {{[po|pods]}}", "kubectl po"),
        ("x {{[-a|--all]}} {{[-l|--long]}}", "x -a -l"),
        ("grep {{[wW]|words}}", "grep {{[wW]|words}}"),
        ("seq {{[0-9]+}}", "seq {{[0-9]+}}"),
        ("nc {{[::]:1965}}", "nc {{[::]:1965}}"),
        ("x {{[a|b|c]}}", "x {{[a|b|c]}}"),
        ("echo \\{\\{literal\\}\\}", "echo \\{\\{literal\\}\\}"),
        ("plain", "plain"),
    ],
)
def test_normalise_command_keeps_the_short_alternative_only(cmd: str, expected: str) -> None:
    assert normalise_command(cmd) == expected


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        (
            "[c]reate an archive and write it to a [f]ile",
            "create an archive and write it to a file",
        ),
        ("E[x]tract g[z]ipped files [v]erbosely", "Extract gzipped files verbosely"),
        ("Start an [Interactive] shell", "Start an Interactive shell"),
        ("Print [no personal information]", "Print [no personal information]"),
        ('Parse [{"age":"26"}]', 'Parse [{"age":"26"}]'),
        ("Use the [-E] flag or [6]", "Use the [-E] flag or [6]"),
        ("No brackets", "No brackets"),
    ],
)
def test_strip_mnemonics_removes_brackets_around_letters_only(text: str, expected: str) -> None:
    assert strip_mnemonics(text) == expected


# --- parse_page --------------------------------------------------------------------------------


def test_parse_page_builds_description_and_examples() -> None:
    page = parse_page(TAR_PAGE, "tar", "common", "common/tar.md")

    assert page == Page(
        name="tar",
        platform="common",
        description="Archiving utility. Often combined with `gzip`.",
        examples=(
            (
                "Create an archive and write it to a file",
                "tar cf {{path/to/target.tar}} {{path/to/file}}",
            ),
            (
                "Extract an archive into a directory",
                "tar xf {{path/to/source.tar}} -C {{path/to/directory}}",
            ),
        ),
    )


def test_parse_page_to_json_has_the_d046_line_format() -> None:
    line = parse_page(LS_COMMON, "ls", "common", "common/ls.md").to_json()

    assert line == (
        '{"name": "ls", "platform": "common", "description": "List directory contents.", '
        '"examples": [{"desc": "List files", "cmd": "ls"}]}'
    )


def test_parse_page_capitalises_the_first_letter_of_example_descriptions() -> None:
    lines = [
        "# x",
        "> [d]escription.",
        "- [c]reate it:",
        "`x`",
        "- éclair:",
        "`x`",
        "- 3 ways:",
        "`x`",
    ]
    text = "\n\n".join(lines) + "\n"

    page = parse_page(text, "x", "common", "common/x.md")

    assert page.description == "description."
    assert [desc for desc, _ in page.examples] == ["Create it", "Éclair", "3 ways"]


def test_parse_page_keeps_non_ascii_text_unescaped() -> None:
    page = parse_page("# x\n\n> Café.\n\n- Run:\n\n`x é`\n", "x", "common", "common/x.md")

    assert "Café." in page.to_json()
    assert page.examples == (("Run", "x é"),)


def test_parse_page_without_examples_is_allowed() -> None:
    page = parse_page("# y\n\n> Only a description.\n", "y", "osx", "osx/y.md")

    assert page.examples == ()
    assert page.description == "Only a description."


@pytest.mark.parametrize(
    "text",
    [
        "> No title.\n",
        "# t\n\n- Example without description:\n\n`t`\n",
        "# t\n\n> Desc.\n\n- Description without command:\n",
        "# t\n\n> Desc.\n\n`t`\n",
        "# t\n\n> Desc.\n\n- One:\n\n- Two:\n\n`t`\n",
        "# t\n\n> Desc.\n\nfree text\n",
        "# t\n\n> Desc.\n\n- Empty command:\n\n``\n",
        "",
    ],
)
def test_parse_page_rejects_an_unexpected_layout(text: str) -> None:
    with pytest.raises(VendorError, match=r"^common/t\.md: unexpected page layout"):
        parse_page(text, "t", "common", "common/t.md")


# --- convert -----------------------------------------------------------------------------------


def test_convert_keeps_common_and_osx_sorted_and_copies_the_licence() -> None:
    snapshot = convert(make_zip(default_files()))

    assert [page.name for page in snapshot.pages["common"]] == ["ls", "tar"]
    assert [page.name for page in snapshot.pages["osx"]] == ["ls"]
    assert set(snapshot.pages) == {"common", "osx"}
    assert snapshot.license_text == LICENSE


def test_convert_ignores_nested_directories_and_non_markdown_files() -> None:
    files = default_files() | {"common/sub/deep.md": LS_COMMON, "common/README.txt": "x"}

    snapshot = convert(make_zip(files))

    assert [page.name for page in snapshot.pages["common"]] == ["ls", "tar"]


def test_convert_without_licence_fails() -> None:
    files = default_files()
    del files["LICENSE.md"]

    with pytest.raises(VendorError, match=r"^zip has no LICENSE\.md$"):
        convert(make_zip(files))


def test_convert_of_bytes_that_are_not_a_zip_fails() -> None:
    with pytest.raises(VendorError, match=r"^not a zip file$"):
        convert(b"not a zip")


def test_convert_of_a_page_that_is_not_utf8_fails() -> None:
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w") as archive:
        archive.writestr("LICENSE.md", LICENSE)
        archive.writestr("common/bad.md", b"# bad\n\n> \xff\n")

    with pytest.raises(VendorError, match=r"^common/bad\.md: not valid UTF-8$"):
        convert(buffer.getvalue())


def test_convert_with_no_pages_fails() -> None:
    with pytest.raises(VendorError, match=r"^zip has no common or osx pages$"):
        convert(make_zip({"LICENSE.md": LICENSE}))


# --- release metadata and checksum -------------------------------------------------------------


def test_release_url_names_the_tag() -> None:
    assert release_url("v2.3") == "https://api.github.com/repos/tldr-pages/tldr/releases/tags/v2.3"


def test_find_assets_reads_urls_and_updated_at() -> None:
    assets = find_assets(release_json(), TAG)

    assert (assets.zip_url, assets.zip_updated_at, assets.sums_url) == (
        ZIP_URL,
        UPDATED_AT,
        SUMS_URL,
    )


@pytest.mark.parametrize(
    ("body", "message"),
    [
        (b"{", "release metadata is not valid JSON"),
        (b"[]", "release metadata has no assets"),
        (release_json(assets=[]), f"release has no {ZIP_ASSET}"),
        (release_json(assets=[{"name": ZIP_ASSET}]), f"release has no {ZIP_ASSET}"),
        (release_json(tag_name="v9"), "release metadata is for tag 'v9', not 'v2.3'"),
    ],
)
def test_find_assets_rejects_bad_metadata(body: bytes, message: str) -> None:
    with pytest.raises(VendorError) as info:
        find_assets(body, TAG)

    assert str(info.value) == message


def test_find_assets_without_checksum_asset_fails() -> None:
    assets = [{"name": ZIP_ASSET, "browser_download_url": ZIP_URL, "updated_at": UPDATED_AT}]

    with pytest.raises(VendorError, match=rf"^release has no {SUMS_ASSET}$"):
        find_assets(release_json(assets=assets), TAG)


def test_check_sha256_returns_the_matching_digest() -> None:
    data = b"zip bytes"
    digest = hashlib.sha256(data).hexdigest()

    assert check_sha256(data, f"{digest}  {ZIP_ASSET}\n", ZIP_ASSET) == digest


def test_check_sha256_accepts_the_binary_marker_and_uppercase() -> None:
    data = b"zip bytes"
    digest = hashlib.sha256(data).hexdigest()

    assert check_sha256(data, f"{digest.upper()} *{ZIP_ASSET}\n", ZIP_ASSET) == digest


def test_check_sha256_mismatch_fails() -> None:
    with pytest.raises(VendorError, match=rf"^sha256 mismatch for {ZIP_ASSET}$"):
        check_sha256(b"zip bytes", f"{'0' * 64}  {ZIP_ASSET}\n", ZIP_ASSET)


def test_check_sha256_without_an_entry_fails() -> None:
    with pytest.raises(VendorError, match=rf"^{SUMS_ASSET} has no entry for {ZIP_ASSET}$"):
        check_sha256(b"x", f"{'0' * 64}  other.zip\nnot a line\n", ZIP_ASSET)


# --- vendor ------------------------------------------------------------------------------------


def test_vendor_writes_a_snapshot_the_provider_loads(tmp_path: Path) -> None:
    out = tmp_path / "tldr"
    zip_bytes = make_zip(default_files())

    summary = vendor(TAG, out, fetch_for(zip_bytes), TODAY)

    assert sorted(path.name for path in out.iterdir()) == [
        "LICENSE.md",
        "SOURCE.json",
        "common.jsonl",
        "osx.jsonl",
    ]
    pages = {page.name: page for page in TldrSnapshotProvider(tmp_path).load()}
    assert sorted(pages) == ["ls", "tar"]
    assert pages["ls"].platform == "osx"
    assert pages["ls"].examples[0].cmd == "ls -1a"
    assert (out / "LICENSE.md").read_text(encoding="utf-8") == LICENSE
    assert summary.pages == {"common": 2, "osx": 1}
    assert summary.sha256 == hashlib.sha256(zip_bytes).hexdigest()


def test_vendor_writes_the_d057_source_record(tmp_path: Path) -> None:
    out = tmp_path / "tldr"
    zip_bytes = make_zip(default_files())

    vendor(TAG, out, fetch_for(zip_bytes), TODAY)

    source = json.loads((out / "SOURCE.json").read_text(encoding="utf-8"))
    assert source == {
        "tag": TAG,
        "url": ZIP_URL,
        "sha256": hashlib.sha256(zip_bytes).hexdigest(),
        "asset_updated_at": UPDATED_AT,
        "license": "CC-BY-4.0",
        "retrieved": "2026-12-03",
        "converter_revision": CONVERTER_REVISION,
    }
    assert (out / "SOURCE.json").read_text(encoding="utf-8").endswith("}\n")


def test_vendor_jsonl_lines_are_sorted_one_page_per_line(tmp_path: Path) -> None:
    out = tmp_path / "tldr"

    vendor(TAG, out, fetch_for(make_zip(default_files())), TODAY)

    common = read_lines(out / "common.jsonl")
    assert [line["name"] for line in common] == ["ls", "tar"]
    assert all(list(line) == ["name", "platform", "description", "examples"] for line in common)
    assert (out / "common.jsonl").read_bytes().endswith(b"}\n")


def test_vendor_fetches_metadata_then_zip_then_sums(tmp_path: Path) -> None:
    fetch = fetch_for(make_zip(default_files()))

    vendor(TAG, tmp_path / "tldr", fetch, TODAY)

    assert fetch.urls == [release_url(TAG), ZIP_URL, SUMS_URL]


def test_vendor_is_idempotent_for_the_same_bytes_on_a_later_day(tmp_path: Path) -> None:
    out = tmp_path / "tldr"
    zip_bytes = make_zip(default_files())
    vendor(TAG, out, fetch_for(zip_bytes), TODAY)
    first = {path.name: path.read_bytes() for path in out.iterdir()}

    vendor(TAG, out, fetch_for(zip_bytes), date(2027, 1, 15))

    assert {path.name: path.read_bytes() for path in out.iterdir()} == first


def test_vendor_with_new_bytes_records_the_new_day(tmp_path: Path) -> None:
    out = tmp_path / "tldr"
    vendor(TAG, out, fetch_for(make_zip(default_files())), TODAY)
    changed = make_zip(default_files() | {"osx/open.md": LS_COMMON.replace("ls", "open")})

    vendor(TAG, out, fetch_for(changed), date(2027, 1, 15))

    source = json.loads((out / "SOURCE.json").read_text(encoding="utf-8"))
    assert source["retrieved"] == "2027-01-15"
    assert source["sha256"] == hashlib.sha256(changed).hexdigest()
    assert [line["name"] for line in read_lines(out / "osx.jsonl")] == ["ls", "open"]


def test_vendor_with_an_unreadable_old_source_record_rewrites_it(tmp_path: Path) -> None:
    out = tmp_path / "tldr"
    out.mkdir()
    (out / "SOURCE.json").write_text("not json", encoding="utf-8")

    vendor(TAG, out, fetch_for(make_zip(default_files())), TODAY)

    assert json.loads((out / "SOURCE.json").read_text(encoding="utf-8"))["retrieved"] == (
        "2026-12-03"
    )


def test_vendor_with_a_bad_checksum_writes_nothing(tmp_path: Path) -> None:
    out = tmp_path / "tldr"
    fetch = fetch_for(make_zip(default_files()), sums=f"{'0' * 64}  {ZIP_ASSET}\n")

    with pytest.raises(VendorError, match="sha256 mismatch"):
        vendor(TAG, out, fetch, TODAY)

    assert not out.exists()


def test_vendor_with_a_page_the_provider_rejects_writes_nothing(tmp_path: Path) -> None:
    out = tmp_path / "tldr"
    out.mkdir()
    (out / "keep.txt").write_text("old", encoding="utf-8")
    files = default_files() | {"common/bad name.md": LS_COMMON}

    with pytest.raises(VendorError, match=r"^converted snapshot is invalid: tldr/common\.jsonl:1"):
        vendor(TAG, out, fetch_for(make_zip(files)), TODAY)

    assert sorted(path.name for path in out.iterdir()) == ["keep.txt"]


# --- main --------------------------------------------------------------------------------------


def test_main_vendors_and_prints_a_summary(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    out = tmp_path / "tldr"
    zip_bytes = make_zip(default_files())

    status = main(
        ["--tag", TAG, "--out", str(out)], fetch=fetch_for(zip_bytes), today=lambda: TODAY
    )

    assert status == 0
    digest = hashlib.sha256(zip_bytes).hexdigest()
    assert capsys.readouterr().out == f"vendored tldr {TAG} ({digest}): common 2, osx 1\n"


def test_main_reports_an_error_on_stderr(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    status = main(
        ["--tag", TAG, "--out", str(tmp_path / "tldr")],
        fetch=FakeFetch({}),
        today=lambda: TODAY,
    )

    assert status == 2
    captured = capsys.readouterr()
    assert captured.out == ""
    assert captured.err == f"vendor tldr: cannot download {release_url(TAG)}\n"
