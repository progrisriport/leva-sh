# Phase 6 review

- Date: 2026-12-03 · Scope: T-6.1 .. T-6.6 · Reviewer: interactive session (Opus, with a Sonnet helper for the
  flaky-test reproduction)

## Scope

`leva.ingest` (`_fingerprint`, `_pipeline`, `_progress`, `_catalog`, `_enrich`, `_lock`, `_builder`, `__init__`), the
read-only `dirs`/`sections` properties added to `leva.sources` in T-6.5, `tests/unit/test_ingest_*.py`,
`tests/integration/test_ingest_build.py`, `tests/support/ingest_fakes.py`, `tests/live/{conftest.py,test_ingest_live.py}`,
`docs/design/leva-sh/reviews/ingest-live.md`, DECISIONS D-052..D-056, PLAN T-6.1..T-6.6 and the R10 lines of T-8.9 and
T-9.2. Checked against PLAN §4 RC, DITS §13, D-002, D-005, D-020, D-022, TEST-STRATEGY (`ingest` row, §3, §5) and
NFR-8/NFR-12. An earlier attempt of this review stopped before writing a note; its test diff
(`.ralph/logs/1127-112239-T-6.R-unfinished.diff`) was read, applied, run and extended, not taken blindly.

Also in scope, as asked: the flaky `tests/unit/test_sources_probe.py::test_timeout_kills_process_group_and_removes_temp_dir`
(Phase 2, reported in the T-5.R entry).

## Checked items

Baseline before changes (HEAD `b8c31e5`): `make check` green, 1867 passed, 18 deselected, ingest 100.0% branch coverage,
overall 99.9%.

1. Public API matches DITS + DECISIONS: ok after F-2. Every difference from DITS §13 is recorded: no `builtins` (D-002),
   `probe_factory` instead of `probes` (D-055), `config_digest`/`clock`/`leva_version`/`content_root`/`timer` and
   `fingerprint() -> Fingerprint` (D-052, D-056), `build(..., *, cancel=None)` (D-056). `BUSY` was not public although
   the composition root needs it to tell a busy lock from other failures (TEST-STRATEGY §3): F-2.
2. Docstrings: ok after F-1. Every module states one responsibility; public items carry Args/Returns/Raises and the
   pre/post conditions of DITS §13 (`build`: old index intact, `.new` removed). `IndexBuilder.build` said the cancel token
   is "checked between phases and entries", which was false during `enrich`: F-1.
3. Only `LevaError` crosses the boundary: ok. Every `OSError` of the build becomes `IngestError("cannot write index:
   <target>")` chained; the lock wraps `BlockingIOError`/`OSError`; the pipeline turns `ManRenderError` into a per-page
   failure; probes raise `IngestError` and only warn. `ContentError` and `KeyboardInterrupt` propagate unchanged after the
   clean-up (D-056). Now pinned end to end for the writer too (F-3).
4. No global mutable state; env, clock and paths injected: ok. `clock`, `timer`, `system`, `leva_version`,
   `config_digest`, `content_root` and `probe_factory` are constructor arguments; no `os.environ`, no `print`; the only
   module constants are `Final`. The logger is `leva.ingest`.
5. Small functions, no duplication, naming: ok after F-1 (C901 passes). The cancel check existed twice (a private helper
   in `_builder` and an inline copy in `_pipeline`); it is now one `check_cancel` in `_progress`.
6. Tests: meaningful and deterministic after F-3/F-4. No sleeps in ingest tests: thread ordering uses `threading.Event`.
   Gaps found: F-3 (failure paths), F-4 (determinism and TEST-STRATEGY §3 man page edge cases end to end).
7. Coverage: ok. ingest 100.0% (gate 90%), overall see "Commands run".
8. No `Any` in public APIs, no `cast`, no `type: ignore` in `leva.ingest`: ok.
9. Layers and arch: ok. `ingest` imports only lower layers (`model`, `sources`, `manparse`, `subcmd`, `content`, `store`,
   `repo`), from package roots only; `lint-imports` 3 kept, 0 broken. 3.11 compatibility: parenthesised context
   managers (3.10+), no `type` statement, no PEP 695, no `itertools.batched`.
10. Docs consistent: ok after the D-055/D-056 amendments and the R10 line in T-9.2. `ingest-live.md` matches the live run
    of this review (see "Live").

Risk spots:

- **Determinism.** Ids follow the `(name, section or "", origin)` order; `render_pages` keeps input order whatever the
  thread timing; sets are only used for membership or are sorted before output. Missing until now: an end-to-end proof
  that the digest is independent of the worker count and of the thread finish order, independent of `built_at`, and
  sensitive to a changed input; and a live rebuild giving the same digest (F-4).
- **Atomic swap.** `.new` is written under the lock, committed and closed by `IndexWriter`, then `Path.replace`d; any
  exception (`BaseException`) removes `.new`. A leftover `index.db.new-journal` from a crashed build is harmless: SQLite
  discards a journal whose header is not valid and the build succeeds (test added in F-3). Kept on purpose: no `fsync` of
  the directory after the swap; the index is a rebuildable cache, and a torn file reads as `MISSING` via `staleness`.
- **Lock.** Non-blocking `flock`, file never deleted, released however the block ends. The second instance fails with
  `BUSY` and a hint instead of waiting; using the existing index belongs to T-9.2 (F-2 makes it possible).
- **Cancel.** Checked before every page (worker and collector), between phases, between written entries, and now before
  every probe and every enriched entry (F-1). Probes run one after another with a 5 s timeout each, so before F-1 a cancel
  during `enrich` could wait for all of them.
- **Failure ratio.** `failures > 0.2 * winners`; skipped stubs never count; zero winners gives an empty page set (no
  division). Kept on purpose: an empty man tree builds an index of executables only; `leva doctor` (T-9.x) reports it.

## Findings

- **F-1** (medium) `ingest/_enrich.py`, `_builder.py`: the cancel token was not checked inside `enrich`. With curated
  `help_probe`s (Phase 7 adds git, brew, diskutil, defaults, launchctl) every probe could run to its 5 s timeout and
  every entry was extracted before the builder's next check, contradicting the `build` docstring ("checked between
  phases and entries") and making the T-8.9 cancel key slow. The cancel check was also duplicated (RC 5).
- **F-2** (low, API) `ingest/__init__.py`: `BUSY` lived only in `leva.ingest._lock`. The composition root must recognise a
  busy lock to "use the existing index" (TEST-STRATEGY §3), but private submodules may not be imported across packages
  (arch tests).
- **F-3** (low, test gap) Failure paths not pinned end to end: an `IngestError` raised by the writer propagates unchanged
  and keeps the old index; a writer `OSError` (disk full, `ENOSPC`) becomes `cannot write index: <target>` chained to the
  original error; lock contention keeps the old index and gives the hint, and the next build succeeds; a leftover
  `-journal` of a crashed build is harmless; cancel during `enrich` stops before the next probe.
- **F-4** (low, test gap) Determinism and TEST-STRATEGY §3 edge cases end to end: digest vs worker count and thread finish
  order (first page held back until the last one started), digest vs clock, digest vs changed config/version (and which
  fingerprint part moves); hostile man pages through the real mandoc build (empty, binary, truncated `.gz`, Latin-1,
  duplicate DESCRIPTION, > 1 MB, multi-name NAME with an alias); a live rebuild with the same digest.
- **F-5** (flaky test, Phase 2) `test_sources_probe.py::test_timeout_kills_process_group_and_removes_temp_dir`: see
  "Flaky test".

Kept on purpose:

- No directory `fsync` after `os.replace` (see "Atomic swap").
- A busy lock fails fast with a hint instead of waiting (D-056); the fallback to the existing index is T-9.2's job.
- `leva.ingest` maps every `OSError` to `cannot write index`, also one raised while reading a man source; `leva.sources`
  and `leva.manparse` already wrap their own `OSError`s, so in practice only writing and swapping reach that branch.

## Fixes

- **F-1** `check_cancel(cancel)` in `_progress` (one copy, used by the pipeline, the enrichment and the builder);
  `enrich(..., cancel=None)` checks before every probe and every entry; `IndexBuilder.build` passes it on and still checks
  after `enrich`. Tests: `test_cancel_set_before_the_call_runs_no_probe_and_no_entry`,
  `test_cancel_set_by_a_probe_stops_before_the_next_probe`, `test_cancel_set_during_extraction_stops_before_the_next_entry`,
  `test_unset_cancel_changes_nothing` (unit) and `test_cancel_during_enrich_stops_before_the_next_probe` (integration);
  they failed before the change (`enrich` had no `cancel`; the integration test saw 13 enrich advances after the cancel).
  `FakeProber` gained an `on_run` hook. D-055 amendment.
- **F-2** `BUSY` re-exported from `leva.ingest`; `test_busy_message_is_public_api_of_the_package` (failed first). D-056
  amendment; R10 line added to PLAN T-9.2.
- **F-3** `test_lock_contention_keeps_the_old_index_and_gives_a_hint`,
  `test_writer_ingest_error_is_unchanged_and_keeps_the_old_index`, `test_writer_oserror_becomes_a_cannot_write_error`,
  `test_leftover_journal_of_a_crashed_build_is_harmless`. They pass on the existing builder: they pin behaviour that D-056
  states.
- **F-4** `test_digest_does_not_depend_on_workers_or_thread_timing`, `test_digest_does_not_depend_on_the_clock`,
  `test_digest_changes_when_an_input_changes`, `test_hostile_man_pages_never_abort_the_build` (real mandoc; asserts the
  exact skipped list, all good pages indexed, the Latin-1 summary, the `leva-alt` alias) and, live,
  `test_rebuild_gives_the_same_digest` (the live builder became the session fixture `real_builder`). They pass on the
  existing code.
- **F-5** see "Flaky test".

Amendments: D-055 (F-1), D-056 (F-2). R10 edits: PLAN T-9.2 builder facts gained the `BUSY` line.

## Flaky test

Not reproduced: 15 runs idle and 25 runs under heavy load (20 `yes` processes plus a parallel `pytest tests/unit` loop)
all passed. Spawn-to-pid-file time of the same script shape under load: mean 0.19–0.25 s, max 0.89 s. A direct measure
of fresh `/bin/sh` scripts showed the cause of that spread: the first exec of a new file averages 0.064 s (max 0.144 s)
against 0.008 s for the second exec of the same file, because macOS scans a new executable on first launch. The timeout
was 3 s since T-2.3, and the test can only fail when the kill lands before the script has written its pid and `HOME`
files, which is exactly what a slow first exec under heavy load (the Ralph loop running agents next to the suite) causes.

Fix instead of quarantine (the cause is known and removable): the fake script answers `warm` with one line and exits,
and the test runs it once through a second `ProbeRunner` before the timed run, so the first-exec cost is paid outside
the 3 s window. The assertions are unchanged. The file passed 3 times in a row after the change and in `make check`.
Residual risk: a host so loaded that even a warm `/bin/sh` needs more than 3 s to run three lines; if that is ever seen,
quarantine the test with a reason and an expiry as the rules say.

## Live

`make live` (with `LEVA_HOME=$(mktemp -d)`): 19 passed, 41 s, including the new `test_rebuild_gives_the_same_digest`
(two builds of this Mac's index in one session give the same `index_digest`) and the T-6.6 assertions (100% of system
executables resolve, summary share ≥ 95%, build ≤ 30 s, index ≤ 100 MB, git/diskutil/launchctl subcommand thresholds).
The `ingest-live.md` numbers still hold; no threshold changed.

## Commands run

- `make check` at `b8c31e5` → green, 1867 passed, 18 deselected, coverage gate passed (baseline).
- `git apply` of the unfinished diff without its `src` change, then `uv run pytest tests/integration/test_ingest_build.py
  tests/unit/test_ingest_lock.py -q` → 1 failed (`test_busy_message_is_public_api_of_the_package`), 34 passed; after F-2
  all pass.
- `uv run pytest tests/unit/test_ingest_enrich.py -q` with the F-1 tests and no `cancel` parameter → 30 failed
  (`TypeError` from the shared `run` helper); after F-1 → 35 passed.
- `uv run pytest tests/integration/test_ingest_build.py tests/unit/test_ingest_lock.py tests/unit/test_ingest_pipeline.py
  tests/unit/test_ingest_enrich.py -q` → 109 passed.
- `uv run ruff format .`, `uv run ruff check .` (one SIM117 fixed), `uv run mypy` (65 files), `uv run lint-imports`
  (3 kept) → green.
- Flaky test: 40 runs by the Sonnet helper (see above); `uv run pytest tests/unit/test_sources_probe.py -q --no-cov` ×3
  after the fix → 31 passed each.
- `LEVA_HOME=$(mktemp -d) make live` → 19 passed.
- `make check` after all changes → green, 1881 passed, 19 deselected, ingest 100.0%, overall 99.9%, coverage gate passed.

## Not run

- `make py311`: 3.11 compatibility checked by reading the changed code (item 9).

## Open items

- The summary share of the live index is 0.9608 against the 95% gate (T-6.6 warning): malformed NAME sections, not a
  parser bug. Revisit in T-7.R or when a curated batch touches those pages; a NAME heuristic would need a DECISIONS entry.
