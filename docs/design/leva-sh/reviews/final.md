# Final quality gate (T-FINAL)

- Date: 2026-12-15 · Version: 0.1.0 · macOS 27.3 (26C62), Apple Silicon · Reviewer: interactive session (Opus)

## Steps

| Step | Result |
|---|---|
| 1. `make check` | green: 2528 passed, coverage gate passed |
| 2. `make live` | green: 1271 passed, also without `MANPATH` (`uv run pytest -m macos_live`) |
| 3. `make py311` | green: 2528 passed |
| 4. Packaging test | green, part of `make check` |
| 5. `leva --help`, `--version`, `--rebuild`, `doctor` in a temporary `LEVA_HOME` | exit 0; 3433 entries in 8.0 s; every doctor line `ok` |
| 6. No open markers | none; the only matches are example data in `grep.yaml` and `mktemp.yaml` (`XXXXXX` templates) |
| 7. Design system snapshot | equal to the external file |

## Success metrics (PRD §7)

| Metric | Target | Result |
|---|---|---|
| System executables with an entry | 100% | met (`tests/live/test_ingest_live.py`) |
| Entries with a summary, where a man page exists | >= 95% | met (same file) |
| Curated commands | >= 150 | 198 |
| Verified examples / exec | >= 85% / >= 60% | 100% / 65.0% (1236 examples, 0 skipped) |
| Gold set in the top 3 | >= 90% | 96% (48 of 50), after tuning five cards on missed queries; unseen control set 90% (27 of 30), D-077 |
| From `leva <cmd>` to a copied example | <= 3 interactions | 1 (`c`), or 2 for another example |
| First launch / next launches | <= 30 s / <= 300 ms | about 8 s / about 250 ms |
| Daily use for two weeks | done | **not met**: installed on 2026-12-15 |

## Coverage (lines and branches, %)

cli 99.3 · clipboard 100 · config 100 · content 100 · ingest 100 · library 100 · manparse 100 · model 100 · paths 100 ·
placeholders 100 · repo 100 · search 100 · sources 100 · store 99.4 · subcmd 100 · tui 97.9 · verify 99.6 · overall 99.3

## Requirements only partly met

- **FR-14** placeholders are copied clean but not highlighted (T-8.11).
- **NFR-5** tried only on Apple Silicon with macOS 27; macOS 13 to 26, Intel, and the terminals of U-1 are untested.
- **NFR-6** the new visual conventions wait for the design system (T-8.11).

## Open

- `[USER]` tasks: U-1 (terminals), U-2 (design system), U-3 (decisions), U-4 (command list), U-5 (10 random cards), U-6 (CI triggers).
- Blocked: T-8.11, by U-2. When it is done, steps 1 to 7 run again.
- Fixed after this gate, the same day: result rows that wrapped (D-063).
- Known defects: `local` without its own card, two gold queries missed (D-077).
