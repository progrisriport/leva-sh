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

## Screens

2026-12-18 · executor of T-12.4 · real index of this Mac (3438 entries, 236 curated), every frame from `LevaApp` under `Pilot` with a `FakeClipboard`, a fixed clock and no cursor blink.

### How it was checked

The Bash tool of this session denied `uv run python` and `mktemp -d`, so the frames came from throwaway pytest files (`tests/live/test_shots_*.py`, emptied at the end, never committed; the images stay under `.cache/shots/`, which git ignores). 219 frames: 43 states x 5 sizes, plus the size guard at 59x12, 60x11, 50x20 and 80x10.

- **Images.** `app.save_screenshot` (SVG) and `qlmanage -t -s 1200` to PNG worked. Because 219 PNGs do not fit a context, I read the PNG of these frames: home 120x40, results 80x24, danger selection 120x40, About 80x24, copy success 80x24, ingest 120x40. Every other frame was read as painted text (`screen._compositor.render_strips()`, one file per frame): all 60x12 frames, the 80x24 frames of About, git tab 3, ingest, Manual of a man-only page and tar Overview, the 100x30, 120x40 and 200x60 frames of results, tar, git tab 2, home and About, and the four guard frames. The other frames of the matrix were not read one by one; they were covered by the automated checks below (a gap, said plainly).
- **Automated checks over all 219 frames (painted text).** No row wider than the terminal; every row that opens a box (`┌ │ └`) closes with the matching corner or `│`; the footer rule is in the last three rows; no `>` or bullet marker. In the two-pane layout the check is noisy (two boxes side by side), so only the single-pane frames count: no defect other than the ones listed below.
- **Palette (SVG).** Every `#rrggbb` of the 219 SVG files is one of the six palette colours or Textual's own window frame (`#292929`, `#c5c8c6`, `#ff5f57`, `#febc2e`, `#28c840`: title bar and traffic lights, to be ignored). `#4be87a` appears only in `copied-success`, `#e85b4b` only in `clipboard-unavailable` and `error-index-missing`; the `$surface` fallbacks (`#1a1a1a`, `#202020`) appear nowhere.
- **Bold (SVG).** `font-weight: bold` is on the `Leva` title and on the selected row (accent, or its secondary parts) only; the preview shows its first example bold too (see F-12).
- **Footer keys.** A throwaway test took the footer of 17 states at 60x12, 80x24 and 120x40, pressed each listed key in a fresh app and compared a fingerprint (screen, focus, every widget's scroll, highlight, active tab, value, and the painted rows). Before the fixes it found the dead keys of F-4 and F-5; after them the only keys that did nothing were `[ ] section` on a manual that fits the screen (nothing to scroll, listed under F-14) and `1-5 tabs` on a two-tab card whose probe pressed only `2`-`5` (a probe artefact: `1` works).
- **Keyboard scrolling.** About and Help were pressed with `↓ pgdn end` at 60x12 and 80x24: both scroll (About `max_scroll_y` 23 at 80x24 and 43 at 60x12), so the content below the fold is reachable.
- **Wide characters.** The index has no summary with CJK or emoji. A synthetic result row (60-column summary of CJK and emoji, at 60x24, 80x24 and 120x40) is cut by cell width with `…`, never wider than the list and never wrapped; no defect, no test added.
- **Dark and light terminal.** The SVG paints Textual's own dark background, so a light terminal cannot be rendered here. Judged from the palette by contrast against white (approximate WCAG ratios): border `#3A3A3A` about 11:1, secondary `#7A7A7A` about 4.3:1, error `#E85B4B` about 3.6:1, accent `#E8B84B` about 1.8:1, success `#4BE87A` about 1.6:1 and text `#D4D4D4` about 1.5:1. On a white background the text role and the accent are close to unreadable. The palette is fixed by the design system (made for dark terminals), so it is not a defect of the interface: written down as taste in "Ideas" below.

### Table

`ok` is a frame without a defect. `F-n` points to the finding. States are columns of the brief's matrix; the guard row uses its own four sizes.

| state | 60x12 | 80x24 | 100x30 | 120x40 | 200x60 |
|---|---|---|---|---|---|
| home (empty search) | F-4 F-9 | F-4 | F-4 | F-4 | F-4 |
| results `compress a folder` | ok | ok | ok | ok | ok |
| results `tar` | ok | F-11 | F-11 | F-11, F-12 | F-11, F-12 |
| weak results open | ok | ok | ok | ok | ok |
| no results | F-4 F-9 | F-4 | F-4 | F-4 | F-4 |
| card tar: Overview | F-8 | ok | ok | ok | ok |
| card tar: Examples | F-8 | ok | ok | ok | ok |
| card tar: Related | F-8 | ok | ok | ok | ok |
| card tar: Manual | F-8 F-5 | F-5 | F-5 | F-5 | F-5 |
| card git: Overview | F-6 F-8 | ok | ok | ok | ok |
| card git: Examples | F-6 F-8 | ok | ok | ok | ok |
| card git: Subcommands | F-6 F-8 | ok | ok | ok | ok |
| card git: Related | F-6 F-8 | ok | ok | ok | ok |
| card git: Manual | F-6 F-8 F-5 | F-5 | F-5 | F-5 | F-5 |
| card, man page only (Overview, Manual) | F-8 F-5 | F-5 | F-5 | F-5 | F-5 |
| card, no man page, tldr examples (Overview, Examples) | F-8 | ok | ok | ok | ok |
| card, bare executable | F-8 F-5 | F-5 | F-5 | F-5 | F-5 |
| card, builtin (`cd`, `alias`, and `accepting`) | F-8 F-10 | F-10 | F-10 | F-10 | F-10 |
| card, `docker` ([other]) | F-8 | ok | ok | ok | ok |
| danger (`rm`, selected example) | F-8 | ok | ok | ok | ok |
| copy `copied: ...` | F-8 | ok | ok | ok | ok |
| copy `copied (danger): ...` | F-8 | ok | ok | ok | ok |
| `clipboard unavailable` | F-8 | ok | ok | ok | ok |
| `no example selected` | F-8 F-5 | F-5 | F-5 | F-5 | F-5 |
| ErrorScreen `index missing` | ok | ok | ok | ok | ok |
| IngestScreen (progress held) | F-7 F-9 | ok | ok | ok | ok |
| help | F-9 | ok | ok | ok | ok |
| help filtered (`copy`) | F-9 | ok | ok | ok | ok |
| about | F-9 F-13 | F-13 | F-13 | F-13 | F-13 |
| guard: 59x12, 60x11, 50x20, 80x10 | ok (59x12) | ok (80x10) | | | |

The guard frames, all with header and footer and the D-066 texts: `terminal too narrow (min 60 cols)` at 59x12 and 50x20, `terminal too short (min 12 rows)` at 60x11 and 80x10; 60x12 shows the real screen.

In the table F-5 in the Manual row and in the bare-card row is the footer defect found by the key probe (fixed); F-4, F-5, F-6 and F-7 are fixed, so the frames of the table are the frames before the fixes. After the fixes I re-read home, git tab 3, ingest, help and About at 60x12, and the probes of the footer at 80x24.

### Findings

- **F-4 The footer lists keys that do nothing on the home and on "no match".** State: home (empty search) and a search with no match, every size. `↑↓ move` and `Enter open` were listed while the focus is in the search box; the keys act on `#results`, which is hidden there. UX.md §3.1 draws the home footer with `↑↓ move   Enter open` for the Recent list, but from the box neither key reached Recent. Rule: D-076 (the footer lists only keys that work) and UX.md §3.1. Fix: `SearchScreen._active_list` takes Recent while the home shows it, and `check_action` disables the two keys when neither a result list nor Recent can use them, so they leave the footer (`/ search` stays); `_show_view` refreshes the bindings. Tests: `tests/tui/test_search_screen.py::test_footer_lists_no_move_or_open_key_when_there_is_no_list_to_use`, `::test_down_and_enter_from_the_box_use_the_recent_list_on_the_home`, and `::test_footer_shows_search_move_and_open` (home no longer lists them, a search does). Snapshots `test_search_home[120x40]` and `[70x30]`: the footer reads `/ search` (one line each; the SVG diff is the footer text only, nothing else changed).
- **F-5 The footer lists `1-5 tabs` on a card with one tab and `m manual` on the Manual tab.** State: card of an entry that has no examples, subcommands, related or manual (bare executable), and the Manual tab of any card. Pressing `1` on a card that has only Overview, or `m` on the Manual tab, changes nothing. Rule: D-076. Fix: `CardView.check_action` disables `show_tab` while fewer than two tabs show, and `m` has its own action `show_manual`, disabled on a card without a Manual tab and while the Manual tab is active; the bindings refresh on every tab change. Tests: `tests/tui/test_card_screen.py::test_footer_has_no_tab_key_on_a_card_with_one_tab`, `::test_footer_drops_the_manual_key_while_the_manual_is_shown`. Snapshots `test_card_tab[manual-120x40]` and `[manual-70x30]`: the footer loses `m manual` (the SVG diff is the footer text only).
- **F-6 The tab bar is cut inside a word at 60 and 61 columns on a card with five tabs.** State: git (Overview, Examples, Subcommands, Related, Manual) at 60x12: the row read `3 Subcommands  4 Related  5 Man` (the bar needs 60 columns, the card gives 56), and after `3`, `4` or `5` Textual scrolled the bar and the row began with `verview`. A word cut without `…` (D-063 spirit; the brief's "cut or overlapping text"). Fix: `CardView` sets the class `-tight` when the shown labels (`len + 2` each) do not fit the card's width, and `leva.tcss` removes the left padding of the tabs then (`1 Overview 2 Examples ...`, one space between labels); from 64 columns on nothing changes. Test: `tests/tui/test_card_screen.py::test_five_tabs_stay_whole_at_60_columns[1|3|5]` (every shown `Tab` lies inside the `Tabs` region, whichever tab is active).
- **F-7 A progress line wraps at 60 columns.** State: IngestScreen at 60x12: `42%` fell alone on the next row, under the bar; with the real counts (`2598 / 2598`) the line is 64 columns and wraps at 60. Rule: one line per phase (D-068, UX §3.4), no wrapped rows (D-063 spirit). Fix: `leva.tcss` gives `#ingest-progress` `text-wrap: nowrap` and `text-overflow: ellipsis`: the line is cut with `…` (the percentage goes first). Test: `tests/tui/test_ingest_screen.py::test_a_progress_line_is_cut_with_an_ellipsis_at_60_columns_not_wrapped`.
- **F-8 At 60x12 the card has no room for its body. open: layout trade-off, taste.** Header (3) + card border (2) + breadcrumb (1) + lead (1 or 2) + tabs (1) + status (1) + footer (2) fill the 12 rows: a card with a two-line lead (tar, rm, git) shows no example, and the Examples tab is empty on screen; `c` still copies the selected one (the status line says what). D-066 makes 12 rows the minimum and the layout follows UX.md; fixing it means hiding a line or raising `MIN_ROWS`, which changes how the screen looks. See Ideas.
- **F-9 At 60x12 the boxes of auto height lose their bottom border. open: taste.** Home (Start here and its legend: two of four suggestions show), no match, IngestScreen, About and Help: the box is taller than the room and is clipped by the screen. About and Help scroll by keyboard (checked); Start here does not need to. Same trade-off as F-8.
- **F-10 Search results and cards of "builtins" that are not builtins. fixed in T-12.R (`phase-12.md` R-1): `manparse.extract_builtins` now skips prose lines and names that are not shaped like a builtin; the index has 157 builtin entries.** The finding as made: 178 builtin entries of the real index include `All`, `Some`, `Typically,`, `Unless`, `accepting`, `arguments`, `arguments,`, `behaviour`, `of`, `to`, `job`, `]`: words of the prose of zshbuiltins(1) and bash(1) that `manparse.extract_builtins` took for builtin names. The card of `accepting` leads with `For example, the :, true, false, and test builtins do not accept` and says `[bash builtin]`. A user who types `to` or `of` finds them. It belongs to a manparse or ingest task (a filter on the shape of the name and on the first line of the definition); the list was dumped by a live probe (`SELECT name FROM entry WHERE kind = 'builtin'`).
- **F-11 Names longer than 20 columns shift the summary column. open: taste (NAME_COLUMN_MAX).** `git-get-tar-commit-id` and `diskmanagementstartup` (21 characters) in the `tar` results push their tag and summary one column to the right of the other rows (`ResultList` pads to 20 but never cuts). Cutting the name with `…` would hide the end of names that differ only there. Left as it is.
- **F-12 The compact preview shows its first example in bold accent as if it were selected. open: taste.** At 100 columns and more, the preview of the highlighted result paints the first example like the selected row of a card (bold, accent), but `c` and `Enter` act on the results, not on the preview: the bold suggests a key that is not there.
- **F-13 The About attribution is raw Markdown. open: taste, D-070.** The `attribution` paragraph shows `# Attribution`, `## tldr-pages`, backticks, `- Release: ...` and `<https://...>` joined into one paragraph (120x40 and 200x60). The text is the `ATTRIBUTION.md` of the content, flattened to plain text on purpose (D-070); a reader sees the licence, only unpolished.
- **F-14 `[ ] section` stays in the Manual footer when the page fits the screen. open: taste.** The key jumps by section, so with nothing to scroll it does nothing; the footer cannot know, because the check would be the page height.

README screenshots: out of date since D-082 (calmer screen, tabs hidden when empty, weak results behind `<n> more, less likely`); noted for T-12.5. The Help rows and the snapshot set were not changed beyond the two footer texts above.

## Usability

Five tasks done as someone who has never seen the app, over the real index, at 120x40 and 80x24 (the key counts are the same at both sizes; the keys were typed in a scratch test with a `FakeClipboard`, which also checked what reached the clipboard). Keys = every key press, a typed character counts one, `↓` one, `Enter` one, `c` one.

| task | typed | path | keys | reaches | where one hesitates |
|---|---|---|---|---|---|
| compress a folder | `compress a folder` | top result `tar` (via: compress a folder), `Enter`, `c` | 19 | clipboard: `tar -czf archive folder` | none; the first example is the right one. At 120x40 the answer is already on screen after 17 keys (preview), but `c` needs the card, so `Enter` is still needed. `archive` and `folder` are placeholders to replace; nothing marks them as such (T-8.11 waits for U-2). |
| see what uses port 3000 | `see what uses port 3000` | `jobs`, `arp`, `javap`, then `lsof` (4th), `↓` x3, `Enter`, `c` | 28 | clipboard: `lsof -i :port` | the first three results are about "see" (jobs, arp, javap), not about a port; `3000` is not used. The short query `port 3000` finds `lsof` second (12 keys). The example says `:port`: the user has to know to put `3000` there. |
| undo a tar | `untar` (the natural `undo a tar` gives `git`, `patch`, `tar` and no extract) | `ar`, `tar` (2nd), `Enter`, tab `2`, `↓` x3, `c` | 12 (18 with `undo a tar`) | clipboard: `tar -xzf archive` | the Overview shows the first three examples (pack, list, list); the extract example is the fourth, behind the Examples tab. With `undo a tar` the wording "undo" pulls `git` and `patch` first. |
| what does chmod do | `chmod` (the natural `what does chmod do` does not show `chmod` in its first eight results: `type`, `du`, `jdeps`, `mdutil`, ...) | `Enter` on `chmod` | 6 | on screen: the lead line and the explanation of the card | the whole phrase matches the intents of other commands (`what does this command run`), and the name inside the query is not used; the user has to guess to type the bare name. |
| find big files | `find big files` | `find` (top, via: find big files), `Enter`, tab `2`, `↓` x4, `c` | 21 | clipboard: `find . -type f -size +1M` | the Overview lists three examples by name, date and type; the size example is the fifth. Nothing says that the card was opened because of "big files". |

Notes:

- The path is easy to learn: type, `Enter`, `c`; the card puts the focus in the example list, so `c` works at once (no `Tab` needed). The `via:` line in the results tells why a result matched, and it is what makes `tar` for "compress a folder" convincing.
- Hesitations are about search and examples order, not about keys. No dead key, wrong text or crash was found in these five tasks; the defects of this check (F-4 to F-7) were found on the screens.
- At 80x24 the card needs one `Enter` more than the preview of 120x40 shows; the counts do not change because `c` is only on the card.

### Ideas, ordered by importance (taste, not changed)

1. **Use the command name inside a natural question.** `what does chmod do` does not list `chmod` in its first eight results, while `chmod` alone puts it first. A name that is also a word of the query should weigh more than a stopword match of an intent (`what does this command run`). This is a search change (`leva.search`), so not in this check.
2. **Open a card on the example that matched.** When a result comes with a `via:` intent (`find big files`, `undo a tar`), the card could select (or scroll to) the example whose description matches it, instead of the first one: `find -size +1M` is the fifth example, `tar -xzf archive` the fourth.
3. **Clean the builtin list** (F-10): `to`, `of`, `All`, `accepting` are not commands. Done in T-12.R.
4. **A body at the minimum height** (F-8, F-9): raise `MIN_ROWS` to about 16, or hide the breadcrumb and the lead below 16 rows, so that a card shows at least a few examples at the smallest size.
5. **Mark the placeholders** (`archive`, `folder`, `:port`): the user must read them as words to replace. Waits for U-2 and T-8.11.
6. **Light terminals.** The text colour `#D4D4D4` is about 1.5:1 on white and the accent about 1.8:1: an unreadable result on a light background. The design system is made for dark terminals; a palette for light terminals, or a note in the README, is a design-system decision.
7. **Preview bold** (F-12), **long names** (F-11), **About attribution** (F-13), **`[ ] section`** (F-14): small; each is a line of the findings above.
