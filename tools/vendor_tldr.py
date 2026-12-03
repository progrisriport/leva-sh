"""Vendor a tldr-pages release as Leva's JSONL snapshot (T-7.2, D-017, D-057, D-058).

Usage: ``python tools/vendor_tldr.py --tag v2.3 [--out src/leva/content/tldr]``. Downloads the
release metadata, ``tldr-pages.en.zip`` and ``tldr.sha256sums``, checks the zip against the
checksum file, converts the ``common`` and ``osx`` pages to the D-046 line format, checks the
result with ``TldrSnapshotProvider`` and only then writes ``common.jsonl``, ``osx.jsonl``,
``LICENSE.md`` and ``SOURCE.json``. Exit status 0 on success, 2 on any error. Network is used only
here (PLAN R8).
"""

from __future__ import annotations

import argparse
import hashlib
import io
import json
import re
import sys
import tempfile
import urllib.request
import zipfile
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from datetime import UTC, date, datetime
from pathlib import Path, PurePosixPath
from typing import Final

from leva.content import TldrSnapshotProvider
from leva.model import ContentError

API_RELEASE: Final = "https://api.github.com/repos/tldr-pages/tldr/releases/tags/{tag}"
ZIP_ASSET: Final = "tldr-pages.en.zip"
SUMS_ASSET: Final = "tldr.sha256sums"
PLATFORMS: Final = ("common", "osx")
LICENSE_FILE: Final = "LICENSE.md"
LICENSE_ID: Final = "CC-BY-4.0"
SOURCE_FILE: Final = "SOURCE.json"
DEFAULT_OUT: Final = Path("src/leva/content/tldr")
# Bump whenever the JSONL output for the same zip changes: content_version hashes SOURCE.json
# only (D-046), so a converter change must show there.
CONVERTER_REVISION: Final = 1
FETCH_TIMEOUT: Final = 60.0

# `{{[short|long]}}`: tldr's notation for alternative spellings of one option or subcommand.
_ALTERNATIVES: Final = re.compile(r"\{\{\[([^\[\]{}|]+)\|[^\[\]{}|]+\]\}\}")
# `[c]reate`: tldr's mnemonic marker around letters of a word.
_MNEMONIC: Final = re.compile(r"\[([A-Za-z]+)\]")
_MORE_INFORMATION: Final = "More information:"
_SUM_LINE: Final = re.compile(r"([0-9A-Fa-f]{64}) [ *](.+)")

Fetch = Callable[[str], bytes]


class VendorError(Exception):
    """A download, checksum, conversion or validation step failed."""


@dataclass(frozen=True, slots=True)
class Page:
    """One converted tldr page in the D-046 line format."""

    name: str
    platform: str
    description: str
    examples: tuple[tuple[str, str], ...]

    def to_json(self) -> str:
        """Return the page as one JSON line (keys in D-046 order, non-ASCII kept)."""
        record = {
            "name": self.name,
            "platform": self.platform,
            "description": self.description,
            "examples": [{"desc": desc, "cmd": cmd} for desc, cmd in self.examples],
        }
        return json.dumps(record, ensure_ascii=False)


@dataclass(frozen=True, slots=True)
class Snapshot:
    """The converted pages per platform (sorted by name) and the zip's root licence text."""

    pages: dict[str, list[Page]]
    license_text: str


@dataclass(frozen=True, slots=True)
class Assets:
    """Download URLs of the release assets and the zip's upload time (D-057)."""

    zip_url: str
    zip_updated_at: str
    sums_url: str


@dataclass(frozen=True, slots=True)
class Summary:
    """What a vendoring run wrote."""

    sha256: str
    pages: dict[str, int]


def normalise_command(cmd: str) -> str:
    """Replace each ``{{[short|long]}}`` with ``short`` (D-017, D-058); leave the rest as is."""
    return _ALTERNATIVES.sub(lambda match: match.group(1).strip(), cmd)


def strip_mnemonics(text: str) -> str:
    """Drop the brackets of mnemonic markers such as ``[c]reate`` (letters only, D-058)."""
    return _MNEMONIC.sub(r"\1", text)


def _layout_error(label: str) -> VendorError:
    return VendorError(f"{label}: unexpected page layout")


def _description(lines: list[str], label: str) -> str:
    quoted = [line[1:].strip() for line in lines if line.startswith(">")]
    kept = [line for line in quoted if not line.startswith(_MORE_INFORMATION)]
    if not quoted or not kept:
        raise _layout_error(label)
    return strip_mnemonics(" ".join(kept))


def _example_desc(line: str) -> str:
    """``- [c]reate it:`` becomes ``Create it`` (mnemonics dropped, first letter capitalised)."""
    text = strip_mnemonics(line[2:].strip().removesuffix(":"))
    return text[:1].upper() + text[1:]


def _examples(lines: list[str], label: str) -> tuple[tuple[str, str], ...]:
    if len(lines) % 2:
        raise _layout_error(label)
    examples: list[tuple[str, str]] = []
    for desc, code in zip(lines[::2], lines[1::2], strict=True):
        is_code = len(code) > 2 and code[0] == code[-1] == "`"
        cmd = code[1:-1].strip()
        if not desc.startswith("- ") or not is_code or not cmd:
            raise _layout_error(label)
        examples.append((_example_desc(desc), normalise_command(cmd)))
    return tuple(examples)


def parse_page(text: str, name: str, platform: str, label: str) -> Page:
    """Convert one tldr Markdown page.

    Pre: the page is ``# title``, one or more ``>`` lines, then ``- desc:`` / `` `cmd` `` pairs
        (blank lines ignored); ``More information:`` lines are dropped from the description.

    Raises:
        VendorError: ``<label>: unexpected page layout`` for anything else.
    """
    lines = [line.strip() for line in text.splitlines() if line.strip()]
    if not lines or not lines[0].startswith("# "):
        raise _layout_error(label)
    body = lines[1:]
    count = 0
    while count < len(body) and body[count].startswith(">"):
        count += 1
    description = _description(body[:count], label)
    return Page(name, platform, description, _examples(body[count:], label))


def _page_files(archive: zipfile.ZipFile) -> dict[str, list[str]]:
    files: dict[str, list[str]] = {platform: [] for platform in PLATFORMS}
    for member in archive.namelist():
        path = PurePosixPath(member)
        if len(path.parts) == 2 and path.parts[0] in files and path.suffix == ".md":
            files[path.parts[0]].append(member)
    return files


def _read_member(archive: zipfile.ZipFile, member: str) -> str:
    try:
        return archive.read(member).decode("utf-8")
    except UnicodeDecodeError as exc:
        raise VendorError(f"{member}: not valid UTF-8") from exc


def convert(zip_bytes: bytes) -> Snapshot:
    """Convert the ``common`` and ``osx`` pages of a tldr-pages zip; keep the root licence.

    Post: pages of each platform sorted by name (the file stem); nested directories, other
        platforms and non-``.md`` files are ignored.

    Raises:
        VendorError: Not a zip, no ``LICENSE.md``, no pages, a non-UTF-8 page or a bad layout.
    """
    try:
        archive = zipfile.ZipFile(io.BytesIO(zip_bytes))
    except zipfile.BadZipFile as exc:
        raise VendorError("not a zip file") from exc
    with archive:
        if LICENSE_FILE not in archive.namelist():
            raise VendorError(f"zip has no {LICENSE_FILE}")
        license_text = _read_member(archive, LICENSE_FILE)
        pages: dict[str, list[Page]] = {}
        for platform, members in _page_files(archive).items():
            converted = [
                parse_page(
                    _read_member(archive, member), PurePosixPath(member).stem, platform, member
                )
                for member in members
            ]
            pages[platform] = sorted(converted, key=lambda page: page.name)
    if not any(pages.values()):
        raise VendorError("zip has no common or osx pages")
    return Snapshot(pages, license_text)


def release_url(tag: str) -> str:
    """Return the GitHub API URL of the release with `tag`."""
    return API_RELEASE.format(tag=tag)


def _asset(assets: list[object], name: str) -> dict[str, str]:
    for asset in assets:
        if not isinstance(asset, dict) or asset.get("name") != name:
            continue
        fields = {key: asset.get(key) for key in ("browser_download_url", "updated_at")}
        if all(isinstance(value, str) for value in fields.values()):
            return {key: str(value) for key, value in fields.items()}
    raise VendorError(f"release has no {name}")


def find_assets(body: bytes, tag: str) -> Assets:
    """Read the zip and checksum asset URLs and the zip's ``updated_at`` from release JSON.

    Raises:
        VendorError: Invalid JSON, no assets, another tag, or a missing asset.
    """
    try:
        release = json.loads(body)
    except ValueError as exc:
        raise VendorError("release metadata is not valid JSON") from exc
    if not isinstance(release, dict) or not isinstance(release.get("assets"), list):
        raise VendorError("release metadata has no assets")
    if release.get("tag_name") != tag:
        raise VendorError(f"release metadata is for tag {release.get('tag_name')!r}, not {tag!r}")
    zip_asset = _asset(release["assets"], ZIP_ASSET)
    sums_asset = _asset(release["assets"], SUMS_ASSET)
    return Assets(
        zip_asset["browser_download_url"],
        zip_asset["updated_at"],
        sums_asset["browser_download_url"],
    )


def check_sha256(data: bytes, sums: str, name: str) -> str:
    """Return the sha256 of `data` when the ``sha256sum``-style `sums` lists it for `name`.

    Raises:
        VendorError: No entry for `name`, or a different digest.
    """
    for line in sums.splitlines():
        match = _SUM_LINE.fullmatch(line.strip())
        if match is None or match.group(2) != name:
            continue
        digest = hashlib.sha256(data).hexdigest()
        if match.group(1).lower() != digest:
            raise VendorError(f"sha256 mismatch for {name}")
        return digest
    raise VendorError(f"{SUMS_ASSET} has no entry for {name}")


def _retrieved(out: Path, sha256: str, today: date) -> str:
    """Keep the recorded retrieval day when the same bytes and converter were used (D-057)."""
    try:
        old = json.loads((out / SOURCE_FILE).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return today.isoformat()
    same = (
        isinstance(old, dict)
        and old.get("sha256") == sha256
        and old.get("converter_revision") == CONVERTER_REVISION
        and isinstance(old.get("retrieved"), str)
    )
    return str(old["retrieved"]) if same else today.isoformat()


def _render(snapshot: Snapshot, source: dict[str, object]) -> dict[str, str]:
    files = {
        f"{platform}.jsonl": "".join(f"{page.to_json()}\n" for page in pages)
        for platform, pages in snapshot.pages.items()
    }
    files[LICENSE_FILE] = snapshot.license_text
    files[SOURCE_FILE] = json.dumps(source, indent=2) + "\n"
    return files


def _write(directory: Path, files: dict[str, str]) -> None:
    directory.mkdir(parents=True, exist_ok=True)
    for name, text in sorted(files.items()):
        (directory / name).write_text(text, encoding="utf-8")


def _validate(files: dict[str, str]) -> None:
    with tempfile.TemporaryDirectory() as scratch:
        _write(Path(scratch) / "tldr", files)
        try:
            list(TldrSnapshotProvider(Path(scratch)).load())
        except ContentError as exc:
            raise VendorError(f"converted snapshot is invalid: {exc.message}") from exc


def vendor(tag: str, out: Path, fetch: Fetch, today: date) -> Summary:
    """Download, check, convert, validate and write the snapshot of `tag` into `out`.

    Post: nothing in `out` changes unless every step succeeded; for the same zip bytes and
        converter revision the written files are byte-identical to the previous run.

    Raises:
        VendorError: Any failed step.
    """
    assets = find_assets(fetch(release_url(tag)), tag)
    zip_bytes = fetch(assets.zip_url)
    sums = fetch(assets.sums_url).decode("utf-8", errors="replace")
    sha256 = check_sha256(zip_bytes, sums, ZIP_ASSET)
    snapshot = convert(zip_bytes)
    source: dict[str, object] = {
        "tag": tag,
        "url": assets.zip_url,
        "sha256": sha256,
        "asset_updated_at": assets.zip_updated_at,
        "license": LICENSE_ID,
        "retrieved": _retrieved(out, sha256, today),
        "converter_revision": CONVERTER_REVISION,
    }
    files = _render(snapshot, source)
    _validate(files)
    _write(out, files)
    return Summary(sha256, {platform: len(pages) for platform, pages in snapshot.pages.items()})


def fetch_url(url: str) -> bytes:
    """Download `url` over HTTPS.

    Raises:
        VendorError: A non-HTTPS URL or any network error.
    """
    if not url.startswith("https://"):
        raise VendorError(f"refusing a non-HTTPS URL: {url}")
    headers = {"User-Agent": "leva-vendor-tldr"}
    request = urllib.request.Request(url, headers=headers)  # noqa: S310 - https checked above
    try:
        with urllib.request.urlopen(request, timeout=FETCH_TIMEOUT) as response:  # noqa: S310 - https checked above
            body: bytes = response.read()
    except OSError as exc:
        raise VendorError(f"cannot download {url}") from exc
    return body


def _today() -> date:
    return datetime.now(UTC).date()


def main(
    argv: Sequence[str] | None = None,
    *,
    fetch: Fetch = fetch_url,
    today: Callable[[], date] = _today,
) -> int:
    """Vendor the tldr snapshot and print a one-line summary; return the exit status."""
    parser = argparse.ArgumentParser(description="Vendor a tldr-pages release (D-017, D-057).")
    parser.add_argument("--tag", required=True)
    parser.add_argument("--out", type=Path, default=DEFAULT_OUT)
    args = parser.parse_args(argv)
    try:
        summary = vendor(args.tag, args.out, fetch, today())
    except VendorError as exc:
        print(f"vendor tldr: {exc}", file=sys.stderr)
        return 2
    counts = ", ".join(f"{platform} {count}" for platform, count in summary.pages.items())
    print(f"vendored tldr {args.tag} ({summary.sha256}): {counts}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
