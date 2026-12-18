# Usability check 0.1.0

2026-12-18 · Mac arm64, macOS 27.3 · real index of this Mac (more than 3400 entries; the first-launch journey asserts that the count shown equals the count of the index) · executor of T-12.3.

## Journeys

Every journey is a test of `tests/live/test_journeys_live.py` (`pytest -m macos_live`; 74 tests). The TUI ones drive `LevaApp` with `Pilot` over a copy of the session index, a `FakeClipboard` and a fixed clock; the CLI ones run the installed `leva` script in a subprocess with a temporary `LEVA_HOME` and no terminal. Entries of each kind are picked from the index, not named.

| # | journey | keys / form | expected | result |
|---|---|---|---|---|
| 1 | first launch, no index | empty home, builder | IngestScreen with header and progress by phase, then home with `index built: N entries` (N = entries of the index) | pass |
| 2 | search by name | `tar`, Enter (also 80x24) | first result `tar`, card titled `tar`, `[curated]` | pass |
| 3 | search by intent | `compress a folder` | `tar`, `zip` or `ditto` in the top 3, with a `via:` line | pass |
| 4 | typing mistake | `grpe` | `grep` among the results or the nearest names | pass |
| 5 | no result | `zzqqxxyy` | `No match for "zzqqxxyy". Try fewer words, or a command name.` and `Nearest:` when there are names | pass |
| 6 | symbols | `[` `-la` `"` `*` `(` `a&&b` `%` `\` | no crash, a list or the no-match text | pass |
| 7 | very long text | 500 characters | no crash, one line in the box | pass |
| 8 | weak results | a query with `<n> more, less likely`, Enter | the weak rows appear | pass |
| 9 | card tabs | `1`..`5`, `h` `l`, `←` `→`, `m`, click on a tab | the tab changes; hidden tabs: the key does nothing | pass |
| 10 | overview scrolling | `pgdn` `pgup` `home` `end` `g` `G`, `↓` `j` `k` | the body scrolls; the selection moves | defect F-1 fixed |
| 11 | copy | `c`, Enter, click, danger example, tldr example, failing clipboard | `copied: <cmd>` (success), `copied (danger): <cmd>` (caution), `clipboard unavailable`, `no example selected` | pass |
| 12 | related | tab 4, Enter, click, name without an entry | card opens and history grows; hint `no entry for <name>` | defect F-1 fixed |
| 13 | subcommands | `git`, tab 3, Enter | card `search › git › git <sub>` | defect F-1 fixed |
| 14 | history | `backspace`, `alt+left`, `alt+right`, click on a crumb | back and forward; the oldest card goes back to search | pass |
| 15 | manual | `m`, `j` `k` `↓` `↑`, `pgdn`, `g` `G`, `[` `]`, `shift+←` `→` | scroll, sections, sideways on a wide page | pass |
| 16 | help | `?`, filter `copy`, `zzz`, `↑↓ pgup pgdn`, `Esc` | matching rows only; `no matching keys`; closes | defect F-2 fixed |
| 17 | about | `a`, `a` / `Esc` | version and index facts; closes | pass |
| 18 | search focus and quit | `/` from a card, `q` in the box, `q` outside, `ctrl+c` | box focused; `q` is text in the box; quit with code 0 | pass |
| 19 | rebuild | `r`, `r` / `r` once | IngestScreen then `index built: N entries`; one `r` only hints `press r again to rebuild` | pass |
| 20 | every kind of entry | curated, tldr-only, man-only, builtin, `[homebrew]`, `[other]`, no man page; by name and by search | right row tag and card texts (`Not explained by Leva yet. The manual is in tab 5.`, `Leva knows only that this command is installed: no manual, no examples.`) | pass |
| 21 | start targets | `StartTarget("query", name)`, `Esc`, `StartTarget("query", words)` | card over an empty home; Esc returns to the empty search; words fill the box | pass |
| 22 | size guard | resize to 50x20 and back | `terminal too narrow (min 60 cols)`, then the same screen as before | pass |
| 23 | `leva --help`, `--version` | | exit 0; usage; `leva 0.1.0 (content <12 hex>)` | pass |
| 24 | `leva --rebuild` | empty home | exit 0, stdout empty, last stderr line `built <path>: <n> entries, ...` | pass |
| 25 | `leva --about` | with and without index | exit 0; facts, or `no index yet` | pass |
| 26 | `leva doctor`, `--offline` | | exit 0; every line `ok` or `warn` | pass |
| 27 | `leva`, `leva tar` | no terminal | exit 2, `leva needs an interactive terminal` | pass |
| 28 | wrong options | `--nope`, `--about --version`, `--rebuild tar`, `doctor --nope`, `doctor extra` | exit 2, usage on stderr | pass |
| 29 | broken `config.toml` | `sections = [` | `--rebuild` exit 1 `error: ...`; `doctor` exit 1 `fail config: ...` | pass |
| 30 | damaged index | garbage bytes in `index.db` | `--about` exit 1 `error:`; `doctor` exit 1 `fail index: ...`; `--rebuild` repairs it | pass |
| 31 | unwritable data folder | `chmod 0o500` | `--rebuild` exit 1 `error:`, no stack trace; `doctor` and `--about` answer | defect F-3 fixed |

### Findings

- **F-1 `j` and `k` dead in the lists of the card.** `src/leva/tui/widgets/{example_list,subcommand_list,related_list}.py`. Cause: only `ResultList` had the `j`/`k` bindings, while the README key table gives `j k` as "move". Fix: shared `MOVE_KEYS` in `tui/widgets/_keys.py`, used by all four lists; the Help row now reads `↑↓  j k  move the selection`. Tests: `tests/tui/test_examples_copy.py::test_j_and_k_move_the_selected_example_like_down_and_up`, `tests/tui/test_subcommands_related.py::test_j_and_k_move_in_the_subcommand_list_like_down_and_up` and `::test_j_moves_in_the_related_list_like_down`; live journeys 10, 12, 13. Snapshots `test_help[120x40]` and `test_help[70x30]` updated (text only).
- **F-2 Help said `?` hides the help.** `src/leva/tui/screens/help.py:26`. Cause: the filter box always has the focus, so `?` is typed as text (D-066) and only `Esc` closes. Fix: the row reads `show this help`. Test: `tests/tui/test_app_shell.py::test_question_mark_in_the_help_filter_is_text_and_the_help_does_not_say_it_hides`; live journey 16.
- **F-3 Stack trace on stderr with an unwritable data folder.** `src/leva/cli/_logging.py:49-67`. Cause: when the log folder could not be created `log_to_file` added no handler, so a `leva` log record with `exc_info` went to the stdlib's last-resort handler and was printed on stderr (D-071). Fix: a `NullHandler` takes the records. Tests: `tests/unit/test_cli_main.py::test_log_to_file_stays_silent_when_the_log_directory_cannot_be_created` (root handlers removed, as in the real process) and `::test_log_to_file_without_a_writable_directory_yields_none`; live journey 31.

The three fixes are recorded in D-085.

### Ideas (taste, not changed)

- `doctor` on an unwritable folder reports the failure per check; one summary line at the end (`2 checks failed`) would be faster to read.
- The first-launch progress shows the phase names of the builder; a percentage would help on a slow Mac, but it is a new element.
- `r` twice has no visible countdown for the second press; the hint line is enough on a fast keyboard.
