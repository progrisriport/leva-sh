# Phase 9 review

- Date: 2026-12-09 · Scope: T-9.1 .. T-9.3 · Reviewer: executor session (Sonnet), confirmed by the Opus reviewer (see "Reviewer confirmation")

## Scope

Code: `src/leva/cli/` (`__init__`, `_args`, `_logging`, `_main`, `_rebuild`, `_runtime`, `_wiring`, `_doctor`, all read in full),
`tests/unit/test_cli_main.py`, `tests/integration/test_cli_wiring.py`, `tests/tui/test_cli_smoke.py` and
`tests/support/cli.py` (read in full); `tests/unit/test_cli_args.py` and `tests/integration/test_doctor.py` were not re-read
line by line (checked through their coverage and the live run below). Also the `IndexBuilder.build` cleanup path
(`ingest/_builder.py`) as reached by `--rebuild`. Checked against PLAN §4 RC, DITS §0 and §15, D-012, D-014, D-015,
D-020, D-032, D-056, D-060, D-066/D-068/D-070, D-071..D-073, PRD FR-1/FR-16/FR-17/FR-20/NFR-1 and the TEST-STRATEGY `cli`
row. Phase 8 screens are out of scope (T-8.11 and T-8.R are still open).

## Checked items

Baseline before changes (HEAD `f25fdc2`): `make check` green, 2476 passed, 258 deselected; coverage `cli` 99.3%, overall
99.5%, gate passed. `make live`: 258 passed, 2476 deselected (29.8 s).

1. Public API matches DITS + DECISIONS: ok. `main(argv=None, *, runtime=None) -> int`, `Runtime`, `make_builder` exported;
   grammar `leva [query...]`, `--about`, `--version`, `--rebuild`, `doctor [--offline]` as in DITS §15 and D-071..D-073.
2. Docstrings: ok. Every module states one responsibility; `main`, `rebuild`, `create_app`, `make_builder`,
   `collect_checks`, `run_doctor`, `log_to_file` carry Args/Returns/Raises. Private helpers are one-liners.
3. Only `LevaError` crosses the boundary: ok. `main` maps `LevaError` to `error:`/`hint:` and exit 1, `KeyboardInterrupt` to
   130; the doctor checks are total (each catches the `LevaError` subclass of its source, `_check_freshness` all of them).
   No third-party error is wrapped in `cli` itself (`sqlite3.Error` is caught in `_check_sqlite`).
4. No global mutable state, env/clock/paths injected: ok. `os.environ`, `Path.home()` and the TTY state are read only in
   `Runtime.from_process`; `LevaPaths.resolve(runtime.env, runtime.home)` is the only path source; `log_to_file` restores
   the `leva` logger (level, propagate, handlers) and closes the handler also when the block raises.
5. Small functions, naming: ok (C901 passes). The D-056 wiring exists once (`leva.cli.make_builder`);
   `tools/build_index.py` delegates to it.
6. Tests meaningful and deterministic: ok. Exit codes 0/1/2/130, the non-TTY message, staleness mapping, busy lock keeping
   the old index, config errors before any builder, log file content and handler removal are asserted; no sleeps. Gap: F-1.
7. Coverage: ok. `cli` 99.3% (gate 85), overall 99.5% (gate 85).
8. No `Any` in public APIs, no unjustified `cast`/`type: ignore`/`noqa`: ok (none in `src/leva/cli`).
9. Layers and arch: ok. `lint-imports` and `tests/arch` are part of `make check`; `cli` has no `subprocess` (binaries are
   checked by file mode, `manpath` goes through `leva.sources`), no `print` outside the command output.
10. Docs consistent: ok after the D-071 amendment (log bullet: commands list and the dropped-record rule).

Risk spots:

- **Exit paths.** `--help` 0, usage error 2 (`parse_args` returns the status; no `SystemExit` leaves `main`, the parser writes
  only to the injected streams), non-TTY TUI launch 2 with exactly `leva needs an interactive terminal` and before any file
  is created, `LevaError` 1, Ctrl-C 130 (also during `--rebuild`: `test_rebuild_interrupted_returns_130`; the real builder
  removes `index.db.new` and keeps the old index on `KeyboardInterrupt`, `test_keyboard_interrupt_cleans_up_and_releases_the_lock`).
- **Staleness.** MISSING/VERSION_CHANGED give `needs_build`, SYSTEM_CHANGED gives `system_changed`, FRESH opens; `create_app`
  never builds (D-068); `--rebuild` never asks for the staleness. Covered with the fake builder and, over the real
  `IndexBuilder`, by `test_launch_staleness_follows_the_real_index`.
- **Real home.** Every test runs under `clean_env` (`LEVA_HOME=<tmp>`); the new live tests build their own env with
  `LEVA_HOME` and `HOME` inside a pytest temp dir.
- **Doctor `--offline`.** The offline set is python, sqlite, content, versions and touches neither the index, the man pages nor
  `make_builder`; confirmed by the live run (4 lines, no `index.db` created).

## Findings

- **F-1** (low, robustness) A record the log handler cannot write (`leva.log` is a directory or not writable while the log
  directory exists) made the stdlib `Handler.handleError` print `--- Logging error ---` and a traceback on stderr. During the
  TUI that is output over the screen, against D-071 "nothing is logged to stdout or stderr" and DITS §0 "details go to the log,
  never to the screen". Test `test_log_to_file_never_writes_to_stderr_when_the_log_file_cannot_be_opened` failed on the
  unfixed tree with the traceback in captured stderr.
- **F-2** (low, test gap) Nothing exercised the real wiring end to end on this Mac: the earlier tasks' manual runs were denied
  and covered by fake-builder tests plus `test_ingest_live`. New `tests/live/test_cli_live.py` runs `main` with the default
  `Runtime` builder, real `manpath`/`mandoc`/`sw_vers` and a temp home (see the transcript).
- **Note N-1** (carried from T-9.2, open) The TUI launch runs `manpath` and `sw_vers` before the app; if either fails the launch
  exits 1 even with a fresh index. Not changed (a new behaviour, T-11.1 decides).
- **Note N-2** `leva.cli` re-exports `Runtime` and `make_builder` only; `create_app`, `configured_builder` stay private and the
  tests that need them import `leva.cli._wiring` (allowed for tests). Nothing to fix.

## Fixes

- **F-1** `_logging._QuietFileHandler` (a `RotatingFileHandler` whose `handleError` drops the record) replaces the plain
  handler. D-071 amended.
- **F-2** `tests/live/test_cli_live.py` (8 tests, `macos_live`).

## End-to-end transcript

The brief's form `LEVA_HOME=$(mktemp -d) uv run leva ...` was denied in Bash in this session as in T-9.1/T-9.2/T-9.3, and I did
not work around the denial with an equivalent script. The same paths ran through `main` in `tests/live/test_cli_live.py`
(`uv run pytest tests/live/test_cli_live.py -m macos_live`, 8 passed, 8.7 s), whose Runtime is the real one except for the
streams, the app runner and the temp `LEVA_HOME`/`HOME`:

| Brief command | Result in the live test |
|---|---|
| `leva --rebuild < /dev/null` | exit 0, stdout empty, stderr `scan...` first line; `built <home>/index.db: 3431 entries, 32 curated, 1 skipped in 8.1s` (8.3 s wall; PRD ≤30 s); index 58 904 576 bytes (56.2 MB; PRD ≤100 MB) |
| `leva --about` | exit 0, shows the version and the index group (`entries`), no `no index yet`, stderr empty |
| `leva doctor` | exit 0, ten `ok` lines: `python 3.13.12`, `sqlite 3.50.4, fts5`, `content 32 curated commands, 5140 tldr pages`, `versions leva 0.1.0, content c3762f592fa6`, `config defaults`, `mandoc /usr/bin/mandoc`, `manpath 7 man dirs, 7 present`, `pbcopy /usr/bin/pbcopy`, `index 3431 entries, 32 curated, built 2026-12-09T06:47:49+00:00`, `freshness up to date` (no warn) |
| `leva doctor --offline` | exit 0, 4 lines, no `index.db` created |
| `leva --version`, `leva --help` | exit 0; `leva 0.1.0 (content ...)`, `usage: leva` |
| `leva ls` (not a TTY) | exit 2, stderr exactly `leva needs an interactive terminal`, stdout empty |
| `leva --about extra` | exit 2, stderr ends `leva: error: --about takes no query` |

Not run as a process: the shell forms themselves (`uv run leva ...` with a real stdin/stdout), so the console script
entry is checked only by `test_the_console_script_points_at_main` and by `main` itself. The manual run is left for the user.

## NFR-1 measurement (input for T-11.1)

`test_tui_launch_preparation_is_fast` times `main(["ls"])` with `interactive=True` and an app runner that returns at once over
the index built above: config load, `manpath`, `sw_vers`, executable scan and the staleness fingerprint, no TUI frame:
**0.050 s** (limit asserted 2.0 s). That is far below the 300 ms bar, so the SYSTEM_CHANGED check can stay before the first
frame; T-11.1 can decide on the TUI's own first-frame time.

## Final numbers

- `make live`: 258 passed before the changes, 266 passed after (258 + 8 new live tests), 2477 deselected.
- `make check` after the changes: green, 2477 passed (2476 + the F-1 test), 266 deselected; `cli` 99.3%, overall 99.5%,
  coverage gate passed.

## Reviewer confirmation

- Read all of `src/leva/cli/` and the diff in full; walked the risk spots again (exit paths, no direct `sys.stdout`
  writes from argparse, TTY check before `LevaPaths.resolve`, staleness mapping, doctor totality: `open_readonly` and
  `Repository` raise only `IndexUnavailableError`, which `_check_index` catches). Agreed with F-1 and F-2; no further
  finding.
- Re-ran: `make check` green (2477 passed, 266 deselected; `cli` 99.3%, overall 99.5%); `make live` green (266 passed,
  2477 deselected, 40.3 s). Rework round: see "Rework after the gate failed on main".
- As a real process: `uv run leva --version` → `leva 0.1.0 (content c3762f592fa6)`, exit 0; `uv run leva --help` →
  `usage: leva [-h] [--about | --version | --rebuild] ...`, exit 0. Both touch no data or log directory.
  `LEVA_HOME=<mktemp -d> uv run leva --rebuild < /dev/null` was denied in Bash for the reviewer too; the remaining
  shell forms are covered only through `main` by `tests/live/test_cli_live.py`.
- Reviewer tidy: `test_tui_launch_preparation_is_fast` carries `@pytest.mark.perf` (it asserts a time budget).

## Rework after the gate failed on main

- The first approved commit (`2627f89`) made the loop's `make check` on `main` fail. `main` had not moved (base `f25fdc2`),
  so the change set was re-applied unchanged. The reviewer's first `make check` here failed too, in a TUI snapshot, and the
  session then crashed in `pytest_textual_snapshot.save_svg_diffs`: its `datetime.utcnow()` call raises a
  `DeprecationWarning`, which `filterwarnings = ["error"]` turns into an exception, so neither the failing snapshot's name
  nor the diff report survived.
- **F-3** (low, test tooling) `pyproject.toml` now ignores exactly that warning from `pytest_textual_snapshot`, so a
  snapshot failure reports its name and writes `snapshot_report.html` instead of crashing the session.
- Three further full runs (`pytest` with and without coverage, `make check` twice) were green (2477 passed, 266
  deselected; 22 snapshots); `make live` green (266 passed). The failure matches the TUI-under-load flakes of T-8.7,
  T-9.2 and T-9.3; with F-3 the next occurrence names the test to quarantine.

## Follow-ups carried forward

- N-1 above (degrade `manpath`/`sw_vers` failure to "open the existing index") for T-11.1.
- Phase 8 notes (footers cut at width, search-box footer, size guard footer, narrow message without a box) stay with T-8.R.
- Flaky TUI tests under parallel-worktree load (T-8.7, T-9.2, T-9.3 entries): quarantine candidates; none seen in this run.
