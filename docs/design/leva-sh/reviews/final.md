# Final quality gate

## Release gate 0.1.0 (2026-12-18)

- Date: 2026-12-18 · Version: 0.1.0 · macOS 27.3, Apple Silicon · Task T-12.R (Ralph executor, Sonnet; checked by the reviewer, Opus) · Tree: branch `ralph/T-12.R`, after Phase 12 (T-12.1 to T-12.5 all `[x]`, none `[!]`)
- One defect found by the review of this task and fixed (R-1, `phase-12.md`): `manparse.extract_builtins` took prose words of zshbuiltins(1) and bash(1) for builtins (T-12.4 F-10). The index has 157 builtin entries instead of 178 rows with 21 non-commands.

### Steps

| Step | Result |
|---|---|
| 1. `make check` | green: `2586 passed, 1545 deselected` in 211.6 s, 24 snapshots passed; ruff, ruff format, mypy, lint-imports and the coverage gate passed |
| 2. `make live` | green: `1545 passed, 2586 deselected` in 238.4 s |
| 2b. `uv run pytest -m macos_live -q` (without `make`, D-078) | green: `1545 passed, 2586 deselected` in 238.9 s |
| 3. `make py311` | green: `2586 passed, 1545 deselected` in 160.8 s |
| 4. Packaging test | `uv run pytest -m integration tests/integration/test_packaging.py -q`: `15 passed` |
| 5a. `uv run leva --help`, `uv run leva --version` | exit 0; `leva 0.1.0 (content 083d9e32b3d7)` |
| 5b. `--rebuild` and `doctor` in a temporary `LEVA_HOME` | measured through `tests/live/test_cli_live.py` (`test_rebuild_builds_the_index_headless`, `test_doctor_reports_everything_ok`), which runs `leva --rebuild` and `leva doctor` in a subprocess against a temporary `LEVA_HOME`, because the loop denies the shell form: `built …/index.db: 3412 entries, 234 curated, 3 skipped in 12.0s`, index 58052608 bytes; `doctor` exit 0 and `ok` on all 10 lines (python, sqlite, content, versions, config, mandoc, manpath, pbcopy, index, freshness) |
| 6. No open markers | `grep -rnE 'TODO\|FIXME\|XXX\|NotImplementedError' src tools tests`: only example data (`grep -r TODO .` in `grep.yaml`, `XXXXXX` templates in `mktemp.yaml`, words in tldr pages), as accepted at T-FINAL; no marker in code or tests |
| 7. Design system snapshot | **not run in the loop** (reading the external file is not allowed). The user runs `diff docs/design/design-system-snapshot.md "/Users/flosh/Desktop/Coding.nosync/Progetti/PyDF Tool/CLAUDE.md"` before tagging; it must print nothing |

The CLI test builds with a temporary `HOME`, so `bun` and `uv` (in `~/.bun/bin` and `~/.local/bin`, D-084) are not found: 234 curated cards instead of 236 and 3412 entries instead of 3417 (the live suite builds with the real home: `entries=3417 man_pages=2783 skipped=1 curated=236`, 9.43 s). Both builds are right for their environment; the skipped ones are `bun`, `uv` and the stub `vidio2(1)`.

### Success metrics (PRD §7)

| Metric | Target | Result |
|---|---|---|
| System executables with an entry | 100% | met (`tests/live/test_ingest_live.py`, passed) |
| Entries with a summary, where a man page exists | >= 95% | met (same file, passed) |
| Curated commands | >= 150 | 236 (234 without `bun` and `uv` installed) |
| Verified examples / exec / skip | >= 85% / >= 60% / < 15% | 1436 examples; exec 898 (62.5%), static 538 (37.5%), skip 0 (0.0%) |
| Gold set in the top 3 | >= 90% (this gate: >= 48 of 50) | 0.96 = 48 of 50; misses `which macos version do i have` (`sw_vers`) and `how long has the computer been on` (`uptime`); unseen control set 27 of 30 (D-077, not measured again) |
| From `leva <cmd>` to a copied example | <= 3 interactions | 1 (`c`), 2 for another example (`usability-0.1.0.md`, journeys) |
| First build | <= 30 s | 9.43 s (live suite), 12.0 s (CLI test, temporary home) |
| Index size | <= 100 MB | 55 MB (`du -h .cache/leva/index.db` prints `55M`; 58052608 bytes in the CLI test) |
| Wheel size | <= 15 MB | 1.1 MB wheel, 2.2 MB sdist (`uv build`, `du -h`) |
| Startup | <= 300 ms | median 246 ms, min 220 ms, max 248 ms over 10 runs (`tools.bench_startup`) |
| Daily use for two weeks | done | **not met**: installed on 2026-12-15, so 3 days |

### Coverage (lines and branches, %)

cli 99.3 · clipboard 100 · config 100 · content 100 · ingest 100 · library 100 · manparse 100 · model 100 · paths 100 ·
placeholders 100 · repo 100 · search 100 · sources 100 · store 99.4 · subcmd 100 · tui 98.0 · verify 99.6 · overall 99.3

### Open

- `[USER]` tasks: U-1 (terminals), U-2 (design system), U-3 (decisions), U-4 (command list), U-5 (10 random cards), U-6 (CI triggers).
- Blocked: T-8.11 (placeholder highlighting, `>` marker), by U-2. When it is done, steps 1 to 7 run again.
- Phase 12 tasks: none is `[!]`; no effect on the release.
- Step 7 (design system diff) was not run here: the user runs it.
- Daily use for two weeks (PRD §7): not met; installed 2026-12-15.
- Open findings of the Phase 12 notes (all are listed as known limits in `docs/release-notes-0.1.0.md`):
  - T-12.1 F-4 `tldr_summary` cuts at `e.g.` (no installed entry affected); F-8 float `==` in `_is_weak`; F-9, F-10 taste.
  - T-12.4 F-8, F-9 (60x12: no card body, boxes lose their bottom border), F-11 (names longer than 20 columns), F-12 (preview bold), F-13 (About attribution as plain Markdown), F-14 (`[ ] section` in the Manual footer) and the contrast on light terminals: taste, for the user.
  - T-12.4 F-10 (prose words indexed as builtins): fixed in this task (R-1), no longer open.
- Known defects carried over: `local` has no card of its own; two gold queries missed (D-077); a question that names a command (`what does chmod do`) can rank other commands first.
- Partly met requirements: FR-14 (placeholders not highlighted, T-8.11), NFR-5 (Apple Silicon with macOS 27 only; macOS 13 to 26, Intel and other terminals untested), NFR-6 (new visual conventions wait for the design system).

### Verdict

Verdict: 0.1.0 can be released: yes (as a source-only release, D-081), after the user runs step 7.
- Every automated gate is green on the current tree, with the real numbers above; the gold set is 48 of 50 and all PRD §7 targets that a machine can measure are met.
- Not yet checked: step 7 (the design system diff, the user runs it), U-1 to U-6, and two weeks of daily use (3 days so far); they are the user's decision and do not block a source-only 0.1.0, whose known limits are written in the README, CHANGELOG and release notes.
- The partly met FR-14, NFR-5 and NFR-6 limit the audience (Apple Silicon, macOS 27, dark terminals) and are stated as known limits; PyPI and brew are postponed, not missing.
- The user publishes: no tag and no release were made.

## T-FINAL record (2026-12-15)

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
