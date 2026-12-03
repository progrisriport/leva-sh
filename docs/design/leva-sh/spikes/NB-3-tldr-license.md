# NB-3 — tldr-pages licence

- Project: Leva (`leva-sh`) · Date: 2026-12-03 · Task: T-7.1 · Status: done
- Related: [ADR-0004](../ADR/ADR-0004-curated-content-verifiable.md) §4–5 · [ANALYSIS R-7](../ANALYSIS.md) ·
  [NOTICE.md](../../../../NOTICE.md) · [DECISIONS](../DECISIONS.md) (D-017, D-057) · [DESIGN-STATUS NB-3](../DESIGN-STATUS.md)

Verdict: **CC BY 4.0 confirmed at v2.3.** The page content of tldr-pages is licensed under the Creative Commons
Attribution 4.0 International License; only the repository's `scripts/` directory is MIT, and Leva vendors no scripts.
The earlier doubt (some sources said CC BY-SA) does not hold for this release. `NOTICE.md` and ADR-0004 §5 are
consistent with it; T-7.2 may proceed.

New fact for T-7.2: the assets of the release are not frozen at the tag. They were re-uploaded on the day of this check,
so the tag does not pin the page content; the sha256 of the downloaded zip does (D-057).

## Method

Network use limited to what T-7.1 names (GitHub API, raw file at the tag, the release zip and its checksum file), into a
throw-away scratch directory; nothing downloaded entered the repo.

1. `GET https://api.github.com/repos/tldr-pages/tldr/releases/latest` → `tag_name` and asset metadata.
2. `GET https://raw.githubusercontent.com/tldr-pages/tldr/v2.3/LICENSE.md`.
3. `GET https://github.com/tldr-pages/tldr/releases/download/v2.3/tldr-pages.en.zip` and `.../tldr.sha256sums`; checked
   the zip against the checksum file; read the root `LICENSE.md` inside the zip with `unzip -p`.

Retrieved 2026-12-03T14:07:54Z.

## Results

| Item | Value |
|---|---|
| Latest release | `v2.3` (created 2025-03-07T08:02:46Z, published 2025-03-07T10:33:27Z), "v2.3 or newer" as expected |
| Licence URL at the tag | `https://raw.githubusercontent.com/tldr-pages/tldr/v2.3/LICENSE.md` |
| Licence statement (one line, quoted) | "This work is licensed under the Creative Commons Attribution 4.0 International License (CC-BY)." |
| Other licence in the file | MIT, for the `scripts/` directory only |
| Copyright line | the tldr-pages team and contributors, 2014 to present |
| `LICENSE.md` sha256 (tag and zip root, identical) | `826498c9793c53709035760c33bd6681e48380d34031320447febe675420ef4d` |
| `tldr-pages.en.zip` sha256 (matches `tldr.sha256sums`) | `3372dba7f03e1c71867c38eac5c47a3d52338b270feb92f73b395dc866a6d57d` |
| Zip size / files | 3 431 467 bytes, 7 720 entries; 4 795 in `common/`, 377 in `osx/` |
| Asset `created_at` = `updated_at` (`tldr-pages.en.zip`, `tldr-pages.zip`, `tldr.sha256sums`) | 2026-12-03T10:28:28Z |
| Timestamps of the zip entries | 2026-12-03 11:20 (local time of the zip builder) |

The zip also contains the pages `common/license.md` and `common/licensor.md`; they document the commands of those names,
not the licence of tldr-pages.

## Conclusion

CC BY 4.0 confirmed at v2.3. Leva's use (a converted snapshot of `common/` and `osx/` pages in JSONL, shown with
attribution, D-017) is an adaptation allowed by CC BY 4.0 as long as the attribution names tldr-pages and its
contributors, links the licence and states that the pages were changed (format conversion and the D-017
normalisations). ADR-0004 §5 (curated content CC BY 4.0, code MIT) stays consistent with it. The R7 path was not
needed: T-7.2 stays open, not blocked.

## Consequence for T-7.2 (D-057)

The release object is from 2025-03-07, but its assets were created on 2026-12-03, three hours before this check: the
release assets are rebuilt and re-uploaded after the release (the content most likely follows the default branch).
Therefore:

- `--tag v2.3` names where the zip comes from, not what it contains. Two runs of the vendoring tool on different days can
  get different bytes for the same tag.
- The reproducible pin is the sha256 of the zip that was actually converted. `SOURCE.json` must record it together with
  the tag, the asset URL, the asset `updated_at` and the retrieval date; the committed JSONL files are the snapshot of
  record.
- "Idempotent" holds for the same zip bytes. A later run that downloads different bytes is a content update: it changes
  `SOURCE.json` (so `content_version` changes) and is reviewed as a diff of the JSONL files.
- The licence check of this note was done on the bytes above; T-7.2 re-reads the root `LICENSE.md` of the zip it
  converts and copies it, so a licence change upstream would show in its diff.
