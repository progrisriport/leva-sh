# Phase 10 review

- Date: 2026-12-15 · Scope: T-10.1 .. T-10.18 · Reviewer: interactive session (Opus)

## Scope and method

All 198 curated files were checked by script, and every example was run again by the live suite. The scripts looked for:
exec examples without a check, regexes that match any output, `\s+` in column layouts, redirections and overwriting commands
without `danger`, cards without notes, and intents shared by several cards. The text of the cards was not read again one by
one; it was reviewed in each batch. U-5 (spot-review of 10 random cards) stays open for the user.

## Metrics

| Metric | Target | Result |
|---|---|---|
| Curated commands | >= 150 | 198 |
| Verified examples (exec or static) | >= 85% | 1236 of 1236 (100%) |
| exec | >= 60% | 804 (65.0%) |
| skip | < 15% | 0 |
| Gold set, expected command in the top 3 | >= 90% | 48 of 50 (96%); unseen control set 27 of 30 (D-077) |
| `uv run pytest -m macos_live` (macOS 27.3) | green | 1269 passed |
| `make check` | green | 2486 passed, coverage gate passed |

54 of the 198 cards have only static examples (network, system settings, interactive or privileged commands).

## Findings

- **F-1** (high, fixed) In a normal shell the cards of `passwd` and `cmp` showed the OpenSSL pages of Homebrew. Fixed in the
  `repair` commit before this one, with a test (D-078). The gates had missed it because `make` sets `MANPATH`.
- **F-2** (medium, fixed) Seven examples of `rm`, `rmdir` and `touch` checked "prints nothing" with `^$`, which matches any
  output. They now use `\A\Z` and pass.
- **F-3** (low, fixed) `diff-side-by-side` used `\s+`, which also matches newlines; now `[ \t]+`.
- **F-4** (low, fixed) The batch notes "For T-10.R" are written in `docs/CONTENT-GUIDE.md`: checks that can fail, the meaning
  of each note kind, programs with two names, quoted YAML booleans.
- **F-5** (low, accepted) Three exec examples (`bzip2-test`, `gunzip-test`, `gzip-test`) check only exit status 0, which is
  the whole answer of `-t`. `fold` and `nl` have no notes: nothing there differs enough to need one.
- **F-6** (low, open) `local` has no card of its own: it needs an origin selector in the attach rule (D-055).
- **F-7** (low, open) A summary that shares one word with the query ranks above a curated intent that has most of them (D-077).
