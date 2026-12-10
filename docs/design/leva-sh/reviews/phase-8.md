# Phase 8 review

- Date: 2026-12-10 · Scope: T-8.1 .. T-8.10 · Reviewer: interactive session (Opus)
- Out of scope: T-8.11 (placeholder highlighting, `>` marker), still blocked by U-2. The review of those two conventions
  belongs to T-8.11 itself; until then placeholders render as plain text (D-065).

## Scope

Code: all of `src/leva/tui/` including `leva.tcss` and `theme.py`, read in full. Tests: `test_app_shell.py`,
`test_snapshots.py` and the footer part of `test_widgets_chrome.py` read; the other TUI tests only through the gate.
Screens: eight of the 22 committed snapshots looked at as images, plus the new or changed ones listed under Fixes.
Checked against PLAN §4 RC, the Flosh design system ("Applicare" 1–6), UX.md, D-012, D-013, D-028, D-030, D-062..D-070, D-075.

## Review checklist (RC)

1. Public API matches DITS + DECISIONS: ok (`LevaApp`, `StartTarget`, `about_text`; refinements in D-062..D-070).
2. Docstrings: ok; every module states one responsibility.
3. Only `LevaError` crosses the boundary: ok; the library calls of the screens report it on the status line or the error screen.
4. No global mutable state: ok; clock, clipboard, library and builder are injected.
5. Small functions, naming: ok (C901 passes).
6. Tests: ok after the fixes. Gap found: the help screen had no snapshot and no size test, which is how F-1 went unseen.
7. Coverage: ok, see Final numbers.
8. No `Any`, no `cast` in `src/leva/tui`; each `noqa` and `type: ignore` carries its code and reason.
9. Layers and arch: ok (part of `make check`).
10. Docs consistent: ok with D-076.

## Design system checklist ("Applicare")

| Rule | Search | Card | Help | Ingest | About | Error | Size guard |
|---|---|---|---|---|---|---|---|
| 1 palette only | ok | ok | ok | ok | ok | ok | ok |
| 2 box-drawing borders | ok | ok | ok | ok | ok | ok | F-3 fixed |
| 3 header and footer | F-2 fixed | F-2 fixed | F-1 fixed | ok | ok | F-3 fixed | F-3 fixed |
| 4 no explicit background | N-1 | N-1 | N-1 | ok | ok | ok | ok |
| 5 no new dependency | ok | ok | ok | ok | ok | ok | ok |
| 6 conventions documented first | T-8.11 | T-8.11 | ok | ok | ok | ok | ok |

Rule 1: the only other colours in the SVGs are Rich's window frame (title, buttons, page colour), not Leva's.

## Findings and fixes

- **F-1** (high) The help screen could not scroll. Its body is 34 rows; the space is 31 at 120x40, 21 at 70x30 and 3 at
  60x12, so at 120x40 or below part of the keys was never visible. Fix: the list is in a `VerticalScroll`; `↑↓ pgup pgdn` scroll it from
  the filter box, and the footer says so. New test and two new snapshots.
- **F-2** (medium) A footer wider than the terminal was cut in the middle of a word (`? h` on the Manual tab at 70 columns).
  Fix: `fit_keys` lists only the pairs that fit whole.
- **F-3** (medium) The size guard listed `/ ? a` although they do nothing there, and its message was not in a box; the
  error screen listed `/` with no home to go to. Fix: `LevaApp.check_action` disables them; box titled `Terminal`; the
  same inner padding on both boxes.
- **F-4** (low) The Manual tab and the option lists had a two-column vertical scrollbar, the other views one. Fix: one everywhere.

## Earlier notes, closed

- "Horizontal scrollbar is two rows" (T-8.10 entry): not so, it is one row in the stylesheet and in the snapshot.
- "Ingest percent may be bold" (T-8.10 entry): it is not bold in the snapshot.
- "Search-box footer lacks `? a q`" (T-8.10 entry): kept. There those letters are text, so listing them would be wrong. See N-2.

## Open notes

- **N-1** Selected text (mouse or shift+arrows) has a `#3A3A3A` background: a highlight without one would be invisible.
  It comes from S-1 and D-012, in a palette colour. Kept as an exception to rule 4.
- **N-2** With the search box focused nothing on screen says how to quit or find the help (`ctrl+c` works). For T-11.x.
- **N-3** At 100–124 columns the preview pane cuts the tab titles (`5 Man` at 120); the keys still work. For T-11.x.
- **N-4** UX.md §3.1 shows the macOS version and entry count in the header; not built, no task covers it.
- **N-5** `Esc` is the only way to close the help while its filter has the focus (`?` is text there), although the key list
  says `?` hides it.

## Final numbers

- Before the changes (HEAD `aba647c`): `make check` exit 0.
- After: `make check` green, 2485 passed, 461 deselected, 24 snapshots; coverage `tui` 98.4%, overall 99.4%, gate passed.
- `make live` was not run: no change outside `leva.tui` and its tests. The app was not run by hand in a real terminal.
