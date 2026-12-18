# Phase 12 review

## T-12.1 Commits after T-FINAL

- Date: 2026-12-17 · Scope: `c6c11b6..bbf150f` (four commits done by hand after the T-FINAL gate) · Reviewer: Ralph executor (Sonnet), checked by the reviewer (Opus)
- The 38 curated YAML cards of the same range belong to T-12.2 and were not read here.

### Scope

| Commit | What | Files read |
|---|---|---|
| `6c99e58` | list rows cut with `…`, not wrapped (D-063 amended) | `tui/leva.tcss`, `tests/tui/test_robustness.py` |
| `7b34e5c` | a calmer screen (D-082): compact preview, weak results, hidden tabs, no tag for macOS section 1, tldr summaries | `tui/screens/search.py`, `tui/widgets/{__init__,card_view,manual_view,result_list}.py`, `search/_searcher.py`, `ingest/_enrich.py`, `tui/leva.tcss`, tests of the TUI, `tests/unit/test_search.py`, `tests/unit/test_ingest_enrich.py`, 4 SVG snapshots |
| `05063d7` | curated cards for programming (D-083) | README only; the YAML is T-12.2's |
| `bbf150f` | home folder commands, `Origin.OTHER` (D-084) | `cli/_wiring.py`, `model/_types.py`, `sources/{__init__,_executables,_manpages,_origin}.py`, `tests/unit/test_cli_main.py`, `test_model.py`, `test_sources_executables.py` |

The diff was read with `git diff c6c11b6..bbf150f -- src/leva ':!src/leva/content/commands' tests tools` next to D-063, D-082,
D-083, D-084 and UX.md §3.2. Every candidate defect of the brief was reproduced with a test before any fix. A fresh index
(`python -m tools.build_index --out .cache/leva/index.db`, 3438 entries) was read for finding F-4.

### RC checklist

| # | Item | Verdict |
|---|---|---|
| 1 | Public API matches DITS + DECISIONS | ok. `SearchResult.weak`, `Origin.OTHER`, `USER_BIN_DIRS`, `CardView(compact=...)` match D-082 and D-084. F-1 and F-3 were places where the code did not do what D-063 and D-082 say |
| 2 | Docstrings | ok. `origin_of_file` now states what happens with a link that cannot be resolved |
| 3 | `LevaError` boundary, `from exc` | ok. No new third-party error crosses a package; the one new `except` (F-2) returns a value, it does not raise |
| 4 | No global mutable state, injected env | ok. `user_bin_dirs` reads `HOME` from the injected env, `os.environ` stays in `cli` |
| 5 | Small functions, no duplication | ok. `ruff` C901 passes; `ResultList.show` / `show_weak` / `_fill` are small |
| 6 | Tests meaningful and deterministic | ok after F-5 and F-6; no sleeps, `pilot.pause()` only |
| 7 | Coverage gates | ok: overall 99.2 %, tui 97.8 %, every gate met (`tools/coverage_gate.py`) |
| 8 | No `Any` in public APIs, no unjustified `cast` | ok |
| 9 | Layers and arch tests | ok: `lint-imports` 3 contracts kept; `tui` imports `SearchResult` from `leva.library` |
| 10 | Docs consistent | ok for what this task touches (DECISIONS amended). The README screenshots still show the screen before D-082: T-12.5 |

### Findings

| # | file:line | finding | severity | fix or reason |
|---|---|---|---|---|
| F-1 | `src/leva/tui/screens/search.py:381` | `_remember` stored the opened result as it was. A result opened from behind the "more" row has `weak=True`, so `#recent` (a `ResultList`) held it behind its own "1 more, less likely" row instead of listing the card: against the Recent rule of D-063 | medium | fixed: `_remember` stores `replace(result, weak=False)`; the results list is unchanged. Test `test_recent_lists_an_opened_weak_result_by_name` failed first (`assert [] == ['tar']`) |
| F-2 | `src/leva/sources/_origin.py:33` | `origin_of_file` calls `Path.resolve()` for every file under `/usr/local`, and `ManPageLocator` calls it for every child of `man<n>/` before `_man_file` filters. Python 3.11 documents a `RuntimeError` for a symlink loop, 3.13 an `OSError` (strict mode); with 3.13 and a real loop `resolve()` returned the path, so the defect is real only where `resolve` raises. A raising `resolve` aborted the whole build | medium | fixed: `except (OSError, RuntimeError)` returns the origin of the place. Tests patch `Path.resolve` to raise both errors (failed first, `RuntimeError: Symlink loop`, `OSError: [Errno 40]`); two more tests use a real loop in a tmp tree that stands for `/usr/local` (`ManPageLocator.locate` and `ExecutableScanner.scan`), they pass on 3.13 before and after. 3.11 was not run here (`make py311` is T-12.R) |
| F-3 | `src/leva/tui/widgets/card_view.py:112` | The card of a subcommand without a page said "Subcommand of X. The manual is in tab 5." also when it has no body (`Library._synthesized_card` gives `sections=()`), and D-082 hides the Manual tab then. The fixture card `git status` is such a card: two tests asserted the wrong text | medium | fixed: the pointer is added only when `card.sections` is not empty. Test `test_subcommand_card_without_a_manual_does_not_point_to_the_hidden_tab` failed first; the two old assertions (`test_card_screen.py`, `test_subcommands_related.py`) were corrected, and `test_subcommand_card_with_a_manual_points_to_its_tab` keeps the other branch |
| F-4 | `src/leva/ingest/_enrich.py:35` | `_SENTENCE_END` cuts a tldr description at an abbreviation: "…formats, e.g. Calibre" gives "…formats, e.g". 18 descriptions of the snapshot have `e.g.`/`etc.` before a capital or a backtick. A description that is empty or only backticks gives `""` | low | not a defect today: of the 33 entries on this Mac that have no man page, no curated card and a non-empty summary, none ends in an abbreviation or looks cut (checked in a fresh index). The entries that match (`ebook-convert`, `esptool`, `nmap`, `ocamlopt`, …) are not installed. Idea for later: split only after a word of more than three letters |
| F-5 | `tests/tui/test_card_screen.py` | After `7b34e5c` no test showed what happens when a card without the active tab replaces a card on its Manual tab, nor that `h`/`l` still work then (`_move_tab` does `shown.index(active_tab)`, which would raise if the active tab were hidden) | low | not a defect: `overview` is never empty, `show` selects it before `_show_tabs`, and Textual's `Tabs` skips tabs with `display=False`. Gap closed with `test_a_card_without_the_active_tab_falls_back_to_overview_and_keys_still_work` |
| F-6 | `tests/tui/test_card_screen.py` | The tests removed in `7b34e5c` covered the preview manual, the preview subcommand/related rows and the empty texts. Those features are gone, except one behaviour with no test: the tab keys (`2`, `5`, `m`, `h`, `l`) do nothing in the compact preview (`check_action`) | low | gap closed with `test_tab_keys_do_nothing_in_the_preview`. Subcommand and related opening from the card screen, history and the empty Manual are still covered (`test_subcommands_related.py`, new F-3 tests) |
| F-7 | `tests/tui/test_robustness.py`, `tests/unit/test_search.py` | Checked for assertions that cannot fail. The two "cut, not wrapped" tests read painted lines and `virtual_size`, as the D-063 amendment says; `test_loose_matches_are_weak_...` asserts that a weak result exists before the `all(...)` over the body hits, so it is not vacuous | – | no change |
| F-8 | `src/leva/search/_searcher.py:296` | `_is_weak` compares floats with `==` (`base == self._weights.body`). It works because both come from the same `Weights` values, but two equal weights (for example `body == partial`) would make both branches fire | low, taste | not changed (Phase 12: taste). `Weights` validation does not forbid it |
| F-9 | `src/leva/sources/_manpages.py:192` | `origin_of_file(child)` runs for every file listed in `man<n>/`, so `resolve()` is called for files that `_man_file` rejects a moment later (only under `/usr/local`) | low, taste | not changed: correct after F-2, the cost is one `realpath` per file |
| F-10 | `src/leva/tui/widgets/result_list.py` | `ResultList.show` with only weak results would show just the "more" row and no highlight. It cannot happen with a search (the best result is never weak, `test_the_best_result_is_never_weak`) and F-1 removed the one other caller | low, taste | not changed |

### Decisions

D-082 and D-084 got an `Amended 2026-12-17:` line each (F-1 and F-3, F-2). No new decision number: the fixes make the code do
what the decisions already say.

### Commands run

- Before the work: `uv run pytest -q` 2549 passed (`make` itself is refused by the permissions of this loop, so its steps were run one by one).
- Failing tests first: `uv run pytest tests/tui/test_search_screen.py -k recent_lists_an_opened_weak`, `tests/unit/test_sources_executables.py`, `tests/tui/test_card_screen.py -k hidden_tab`.
- After the fixes: `uv run ruff format .`, `uv run ruff check .` (clean), `uv run mypy` (105 files, clean), `uv run lint-imports` (3 kept, 0 broken).
- `uv run pytest --cov --cov-report=term-missing:skip-covered --cov-report=json` 2559 passed, 24 snapshots passed; `uv run python tools/coverage_gate.py coverage.json` passed (overall 99.2 %).
- `uv run pytest -m macos_live -q -o log_cli=true --log-cli-level=INFO`: 1471 passed; gold set 50 queries, top-3 share 0.96 (48 of 50, same two misses as before).
- `uv run python -m tools.build_index --out .cache/leva/index.db` for F-4 (3438 entries, 236 curated, 1 skipped).
- Reviewer (Opus): `make check` green (2559 passed, coverage gate passed); `make live` and `uv run pytest -m macos_live -q` 1471 passed each.

## T-12.R Release gate

- Date: 2026-12-18 · Scope: `git diff 9156cd9..HEAD` (55 files: code, tests, snapshots, docs and YAML) · Reviewer: Ralph executor (Sonnet), checked by the reviewer (Opus)
- Read: every line of the code and test diff (`src/leva` without the YAML, `tests/unit`, `tests/tui`, the snapshots by their `git diff`, `tests/live/test_journeys_live.py` for sleeps, skips and ignores); for the docs, the numbers of README, CHANGELOG, release notes and `final.md` against what the gates printed.

### RC checklist

| # | Item | Verdict |
|---|---|---|
| 1 | Public API matches DITS + DECISIONS | ok. No public signature changed in Phase 12; `tui.widgets._keys.MOVE_KEYS` is a private module. `extract_builtins` keeps its signature; its post condition (the names of builtins) is now true (R-1) |
| 2 | Docstrings | ok. `log_to_file`, `origin_of_file`, `check_action`, `_fit_tabs`, `_synopsis_terms` and `_name_of` say what they do and why |
| 3 | `LevaError` boundary, `from exc` | ok. The new `except` clause (`origin_of_file`) returns a value and never raises across a package |
| 4 | No global mutable state, injected env | ok. `MOVE_KEYS`, `_NAME`, `_SYMBOL_NAMES` and `_PROSE` are immutable constants; `os.environ` stays in `cli` |
| 5 | C901 <= 10, no duplication, naming | ok (`ruff check` clean). `MOVE_KEYS` removed the `j`/`k` duplication between five lists; `_TAB_PADDING = 2` repeats the default padding of a Textual `Tab` (one line in `leva.tcss`, `CardView.-tight`) |
| 6 | Tests meaningful, deterministic | ok. No `sleep` in the diff; `pilot.pause()` only. `tests/live/test_journeys_live.py` has four data-dependent `pytest.skip` (each with a reason); none was taken: `1545 passed`, no skipped test. See R-2 |
| 7 | Coverage gates | ok: overall 99.3 %, tui 98.0 %, store 99.4 %, cli 99.3 %, verify 99.6 %, every other package 100 % (`tools/coverage_gate.py`) |
| 8 | No `Any` in public APIs, no unjustified `cast` | ok. The `# type: ignore` and `# noqa` of the journeys test carry a code and a reason |
| 9 | Layers and arch tests | ok: `make check` runs `lint-imports` and the arch tests |
| 10 | Docs consistent | fixed. The release notes, README and CHANGELOG quoted 3438 entries and a known limit about builtins; R-1 and R-3 corrected them. `final.md` says what was and was not run (R-4) |

### Findings

| # | file:line | finding | severity | fix or reason |
|---|---|---|---|---|
| R-1 | `src/leva/manparse/_builtins.py` (`_synopsis_terms`, `_name_of`) | (T-12.4 F-10.) `extract_builtins` took the first token of every term line of a definition item. In zshbuiltins(1) and bash(1) the introductory prose of the section is read as definition items, and a wrapped synopsis gives its continuation line as a term: `All`, `Some`, `Typically,`, `Unless`, `accepting`, `arguments`, `behaviour`, `confusion`, `entries;`, `letter`, `of`, `options.`, `processing.`, `that`, `to`, `{1..9}'` (prose), `]`, `delim]`, `wordlist]` (continuations) and `job` (the argument line `job ... &` of `bg`, `fg`, `disown`): 21 of the 178 builtin rows of the index. A search for `to` or `of` found a card that said `[bash builtin]` | medium (a real defect of the index, not taste) | fixed with three rules: a term line with a backtick or an apostrophe, or that ends a sentence (`word.`, `;`, `,`), is prose, and so is the line before it (a wrapped sentence); a line that comes while a `[` of the line before is still open is a continuation; a name must be a symbol (`. : [ -`) or `[a-z][a-z0-9_-]*` and must not be followed by `...`. Tests failed first (`assert ['Some', 'avoid', ..., 'real'] == ['real']`); six new tests (13 cases) in `tests/unit/test_manparse_builtins.py`. Checked against the real pages: every name found in zshbuiltins(1) and bash(1) is a command, and no real builtin of the old index is missing. After the fix the live index has `builtins=157` |
| R-2 | `tests/live/test_journeys_live.py:156,423,738,1095` | Four `pytest.skip` for a Mac that has no entry of some kind, no weak result for the candidate queries, no related command, or a man-only pick with examples | low | not changed: the skip depends on the data of the Mac, the reason is in the message, and a skip would show in the count (`1545 passed`, none skipped). Same pattern as `test_ingest_live.py` |
| R-3 | `README.md`, `CHANGELOG.md`, `docs/release-notes-0.1.0.md` | Numbers that no run reproduces: `3438 entries` and `8.6 s to 12.0 s` (T-12.5), `236 of 3438 have a curated card`; the live CLI test reports 3412 entries and 234 curated, the live suite 3417 and 236; a known limit about prose builtins that R-1 removes | medium (RC 10) | fixed: README "about 3400 commands (3417 with the developer's home, 3412 with an empty one)"; release notes "3417 commands ... 3412 and 234 when the home has no `bun` and no `uv`", "9.4 s to 12.0 s", the builtin limit removed (also from CHANGELOG). The two cards missing in the CLI test are `bun` and `uv`: that test runs with a temporary `HOME`, so `~/.bun/bin` and `~/.local/bin` (D-084) are not scanned (a listing of the three user bin folders shows only `bun`, `uv` and `uvx`; the live suite builds with the real home and attaches 236 of 236, `test_every_curated_command_is_attached_to_an_entry`). T-12.1 F-4 and F-8, open and not in the release notes, are now one known limit there |
| R-4 | `docs/design/leva-sh/reviews/final.md` | Step 7 (the design system diff) cannot run in the loop (reading the external file is not allowed) | medium (a step not run is not a pass) | recorded as `not run in the loop`, with the exact command for the user, in the steps table, in Open and in the verdict |
| R-5 | `docs/design/leva-sh/reviews/usability-0.1.0.md` | F-10 still said `open` | low | marked fixed in T-12.R |

### Decisions

None. R-1 makes the code do what DITS gives for `extract_builtins` (the names of the builtins) and D-043 (the section lists builtins); no decision is refined, so DECISIONS.md is unchanged.

### Commands run

- `make check` before the work: green (2573 passed). After the work: `uv run ruff format .`, `make check` green: `2586 passed, 1545 deselected`, 24 snapshots passed, coverage gate passed.
- Failing first: `uv run pytest tests/unit/test_manparse_builtins.py -q -x` (`assert ['Some', 'avo..., 'real', ...] == ['real']`); then 48 passed.
- `make live`: `1545 passed, 2586 deselected in 238.37s`. `uv run pytest -m macos_live -q`: `1545 passed, 2586 deselected in 238.91s`. `make py311`: `2586 passed, 1545 deselected in 160.78s`.
- `uv run pytest -m integration tests/integration/test_packaging.py -q`: 15 passed. `uv run leva --version`: `leva 0.1.0 (content 083d9e32b3d7)`; `uv run leva --help` printed the usage.
- `uv run pytest -m macos_live tests/live/test_cli_live.py -q -o log_cli=true --log-cli-level=INFO`: 10 passed; `3412 entries, 234 curated, 3 skipped in 12.0s`; every `doctor` line `ok`. `tests/live/test_ingest_live.py` with the log on: `entries=3417 man_pages=2783 skipped=1 curated=236 seconds=9.43`, `builtins=157`.
- `make verify CMD=ls`: 8 passed; `--stats`: 1436 examples, exec 898 (62.5%), static 538 (37.5%), skip 0 (0.0%); `du -h .cache/leva/index.db`: `55M`.
- Gold set (`-m macos_live tests/live/test_gold_set.py`; the form without `-m macos_live` deselects it): `top-3 share 0.96`, the two known misses.
- `uv run python -m tools.bench_startup`: median 246 ms, min 220 ms, max 248 ms. `uv build` into a temporary folder: wheel 1.1M, sdist 2.2M.
- Denied by the loop and not run: `leva --rebuild` and `leva doctor` as shell commands (measured through the live CLI test instead) and the design system diff (step 7).
