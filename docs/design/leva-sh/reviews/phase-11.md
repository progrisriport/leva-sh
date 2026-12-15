# Phase 11 review

- Date: 2026-12-15 · Scope: T-11.1 .. T-11.5 and the two repairs made in between · Reviewer: interactive session (Opus)

## Scope and method

The whole diff of `src`, `tools`, `tests`, the workflow and the docs since `e9b08d8` was read against PLAN §4 RC. The app was
installed with `uv tool install` and driven in a pseudo-terminal at 120x34, 100x24 and 80x24: first run without an index,
search, card, scrolling, quit. The documents were checked against the code by the design agent (morasca), read-only.

## Findings

- **F-1** (high, fixed) At 24 rows, the standard terminal height, opening a card scrolled its explanation off the screen, and
  the notes were out of reach of the keyboard. The Pilot tests used taller screens. Fixed with tests (D-080).
- **F-2** (medium, fixed) The startup benchmark measured uncompiled modules when the shell sets `PYTHONDONTWRITEBYTECODE`.
  An installed Leva shows its header after about 250 ms (D-079).
- **F-3** (low, fixed) `snapshot_report.html` was committed by mistake in `489fcde`; removed and ignored.
- **F-4** (medium, fixed) The design docs did not point to DECISIONS, UX.md promised find-in-page in the manual, the spike notes
  linked code that is not in the repository, PyPI and Homebrew were promised for v1.0, and three amendments were missing under
  the decisions they change. See D-081 and the amendments of D-040, D-062, D-066 and D-079.
- **F-5** (low, fixed) README: minimum macOS, the programs Leva runs, and how the gold set was tuned. The package metadata
  said `MIT` only, although the wheel also holds CC BY 4.0 content.
- **F-6** (low, open) Long summaries wrap in the result list, against D-063. Fixed after this review, with the user's go-ahead.
- **F-7** (low, open) `OverviewExampleList` reads two private attributes of Textual's `OptionList`; `textual` is capped below 9
  and a test covers the behaviour.
- **F-8** (low, open) The CI workflow has never run on GitHub (U-6).

RC items without findings: public API and docstrings, error boundary, no global state, small functions, coverage, layers.
