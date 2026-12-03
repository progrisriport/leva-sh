# Attribution

Leva's curated command content (`commands/*.yaml`) is © 2026 progrisriport and licensed under
CC BY 4.0: <https://creativecommons.org/licenses/by/4.0/>.

System man pages are read on your Mac when Leva builds its index. They are not redistributed
with Leva.

## tldr-pages

Leva bundles a converted snapshot of the English `common` and `osx` pages of
[tldr-pages](https://github.com/tldr-pages/tldr), © the tldr-pages team and contributors,
licensed under CC BY 4.0: <https://creativecommons.org/licenses/by/4.0/>. The licence text is
bundled as `tldr/LICENSE.md`.

- Release: `v2.3`, asset `tldr-pages.en.zip`
- sha256 of the converted zip: `3372dba7f03e1c71867c38eac5c47a3d52338b270feb92f73b395dc866a6d57d`
- Retrieved: 2026-12-03 (details in `tldr/SOURCE.json`)

Changes made to the pages:

- converted from Markdown to one JSON line per page (`tldr/common.jsonl`, `tldr/osx.jsonl`);
- "More information" links removed from descriptions, the remaining description lines joined;
- alternative spellings such as `{{[-x|--long]}}` reduced to their short form `-x`;
- mnemonic brackets such as `[c]reate` removed, and the first letter of each example
  description capitalised;
- the trailing colon of example descriptions removed.

Leva does not verify these examples.
