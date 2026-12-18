# Ralph loop progress

## 2026-11-20T23:41:18Z T-0.1 Repo constitution: CLAUDE.md, DECISIONS.md, gitignore, design-system snapshot — DONE
- Wrote `CLAUDE.md` (10 `##` sections: docs map, language, architecture + D-002 layers, coding, testing, TUI, content, safety, commands, git).
- Wrote `docs/design/leva-sh/DECISIONS.md`: D-001..D-024 copied verbatim from PLAN Appendix A (checked line by line with a python3 one-liner); new entries go under "Later decisions" from D-025.
- `.gitignore`: added `.venv-*/`, `.cache/`, `.coverage*`, `coverage.json`, `htmlcov/`, `.hypothesis/`, `spikes/out/`.
- `docs/design/design-system-snapshot.md` was already committed; compared with the external file via the Read tool (identical, 118 lines). Bash `diff` on the external path is denied by permissions in this loop, so later checks of that file must use Read.
- Permission notes for next iterations: Bash commands that touch paths outside the repo, and commands not in `scripts/ralph.sh` ALLOWED_TOOLS (e.g. `git config`, `git -C`), are denied; prefer one allowed command per call. The working dir is the repo root, so plain relative paths work.
- `make check` does not exist yet; it arrives with T-0.2/T-0.3.

## 2026-11-21T00:10:00Z T-0.2 Python project scaffold — DONE
- pyproject (hatchling, PEP 639 license), `.python-version` 3.13, `uv.lock`, Makefile (check/lint/fmt/type/arch/test/cov/live/verify/py311), 17 D-002 packages (docstring only), `py.typed`, `tools/__init__.py`, `tests/unit/test_package.py` (21 tests).
- Resolved: textual 8.2.8, pytest 8.4.2 (syrupy 4.8.0 requires pytest<9, confirmed), pytest-asyncio 1.5.0, ruff 0.17.6, mypy 2.4.1, import-linter 2.17.
- Ruff 0.17 formats Python blocks inside Markdown: added `extend-exclude = ["*.md"]` so design docs are never touched.
- Added ruff `isort.required-imports = from __future__ import annotations` (enforces CLAUDE.md; docstring-only modules exempt).
- tui forbidden contract uses `allow_indirect_imports = true` (tui reaches repo/search via library). All 3 contracts KEPT.
- `make check` has no coverage gate yet (T-0.3 adds `tools/coverage_gate.py`). `make verify` calls `uv run leva --rebuild`, which exists only after T-9.1; T-7.4 owns the target.
- No Python 3.11 installed locally; `make py311` will make uv download it (T-11.x). Heredoc `cat >>` is denied in this loop; use Edit for PROGRESS.md.

## 2026-11-21T03:01:04Z T-0.3 Test harness and architecture fitness functions — DONE
- `tests/conftest.py`: autouse `clean_env` (LEVA_HOME=tmp_path, HOME=tmp_path/home, pinned locale/TZ/width), Hypothesis profile `leva`, `tryfirst` hook adding integration/tui/macos_live markers by top-level dir; `pytest_plugins = ("pytester",)`.
- `tests/arch/rules.py`: pure AST checker (`find_violations`, `source_modules`, `Restriction`, `PrivateImport`, `RULES`); qualified-name matching, superset scope recorded as D-025. `tools/coverage_gate.py` (D-026) is now the last step of `make check`/`make cov`; exits 0/1/2.
- Marker test runs the real conftest + real pyproject pytest options in pytester (in-process, `-p no:textual-snapshot`: that plugin's per-process temp dir breaks under nested sessions; `timeout` excluded so the inner SIGALRM does not cancel the outer one).
- pyproject: targeted filterwarnings ignore for pytest-socket's pre-raise UserWarning; ruff `known-first-party = ["tests", "tools"]` (repo root is not a ruff src root).
- Tests import helpers as `from tests.support.fake_bin import fake_bin` / `from tests.arch.rules import ...` (`tests` is a namespace package; `pythonpath = ["."]`). Test code also passes `mypy --explicit-package-bases tests/...` (not gated).
- `tests/` own `tmp_path` contains `home/` (from clean_env): tests that list `tmp_path` must account for it.

## 2026-11-21T03:22:10Z T-0.4 Spike S-2: mandoc on sample pages + full benchmark — DONE
- `spikes/s2_mandoc.py` (`--quick`, `--json`, `--repeat`) + `docs/design/leva-sh/spikes/S-2-mandoc.md`. 2598 unique non-stub pages, 0 failures; 8 workers 4.18 s median (plateau from 4 workers). No U-S2.
- D-007 confirmed + amended (cwd = man root; header/footer-only output is a failed render; mandoc exits 0 even for garbage). D-004 amended (manpath needs user PATH/MANPATH), D-005 amended (winner chosen with stubs; stub → alias / render itself / skip), D-008 clarified (full match), D-027 new (rendered layout: any-case column-0 headings, per-page deflist indents, inline terms).
- R10 edits applied to T-2.2, T-2.4, T-2.5, T-2.6, T-6.3 (see the doc's "Impact on plan").
- Bash `ls`/`uname`/`xcode-select` on system paths are denied in this loop; Glob works on system paths but does not follow Homebrew symlinks. Run system probes through a spike/test script via `uv run`.
- Raw reports live in gitignored `spikes/out/`. openssl has no man1 page on this Mac (no `.1ssl` files).

## 2026-11-22T01:00:00Z T-0.5 Spike S-3: FTS5 availability and index size — DONE
- `spikes/s3_probe.py` (stdlib, Python 3.9 compatible, 9 required + 7 informational checks) and `spikes/s3_fts5.py` (`--quick`, `--json`, `--repeat`); findings in `docs/design/leva-sh/spikes/S-3-fts5.md`.
- Interpreters: project 3.13.12/SQLite 3.50.4, `/usr/local/bin/python3` 3.12.2/3.45.1 (no dbstat), `/usr/bin/python3` 3.9.6/3.54.0; no Homebrew Python. All required checks ok everywhere.
- Prototype index of 2598 pages: 41.05 MB after VACUUM (45.51 MB after optimize+ANALYZE); 76% is `doc_section`. Build ~3.8 s (render 3.06 s). FTS p95 0.23 ms, ro open + first query 0.3 ms.
- D-006 amended: finalize inserts FTS rows itself (`'rebuild'` is rejected on contentless tables; overrides DITS §9 "FTS rebuild"), then `'optimize'`; `open_readonly` uses `Path.as_uri() + "?mode=ro"` and runs `PRAGMA user_version` before returning (garbage files fail only at the first query).
- D-032 new: no LIKE fallback in v1 (changes ANALYSIS R-11); without FTS5 the build fails with IngestError and doctor names it.
- Warnings: bm25 alone ranks `ls` 4th and `tar` 2nd (unicode61 splits `git-ls-tree`): T-5.1's name stage must fix it. Unquoted `name:x` silently becomes a column filter: T-4.4 must quote every token and double embedded `"`.
- Reviewer fixes: probe quoting check extended (`AND`, `:`, `*`, `""`), `--repeat` < 1 rejected, D-006 no longer requires optimize after the commit.

## 2026-11-22T05:45:00Z T-0.6 Spike S-1: Textual transparent background (automated part) — DONE
- `spikes/s1_textual_background.py`: demo app (`--variant transparent|surface`, `--bare`, `--seconds`), pty analyzer (`--analyze`, `--json`, `--size`), `--selftest` for `parse_sgr`/gate. Findings in `docs/design/leva-sh/spikes/S-1-textual-background.md` (12 numbered findings).
- Recommended run writes only bg `49`, all fg in palette, glyphs `┌┐└┘│─`; output is deterministic across runs. `SURFACE_FALLBACKS` is empty: no widget needs `#1A1A1A`/`#202020`.
- D-012 amended; R10 edit to T-8.1 (copy the S-1 Theme/TCSS, mandatory `ansi-background`/`ansi-foreground`, palette test allows only `ansi_default`/`transparent` as backgrounds).
- Warnings for T-8.x: `Input:ansi` hard-codes cursor/placeholder (only app CSS on component classes beats it); `Input` `-invalid` and `.input--suggestion` are not overridden (tall border, dim): override if a validator/suggester is added. Any new widget (DataTable, Markdown, Select...) must be run through an analyze-style capture.
- The analyzer needs `COLORTERM=truecolor`, else Rich downgrades to `38;5;n`. U-1 (manual check in Terminal.app/iTerm2/Ghostty) stays open and non-blocking.
- Reviewer fixes: forbidden glyphs now include the Underline `╸╺`; theme name not duplicated; doc notes layout-only CSS omissions and the uncovered Input states.

## 2026-11-22T04:40:26Z T-0.7 Design-system update proposal (text only) — DONE
- `docs/design/leva-sh/design-system-update-proposal.md`: blocks P-1..P-7 (Italian proposed text), "Where to insert" anchored on the 118-line snapshot (apply bottom-up), diff summary, rationale, open questions. External file untouched.
- Key finding (round 1): `pydf-tool` is already a Textual app (`tui.tcss` with `$surface` container backgrounds, accent-border selection, Textual `ProgressBar`, capitalised Italian status). The proposal therefore scopes rules: P-3 rules tagged [tutti]/[nuovi], P-4 items tagged [comune]/[Leva]; transparent `ansi=True` background is preferred and required for new projects and `leva-sh`, `$surface` containers stay approved for existing ones. Section "Impact on pydf-tool" states no impact per block.
- V-1..V-6 = ADR-0005 conventions 1–6 (V-1 per D-028 `<name>` display); V-7..V-13 from UX.md, D-013, D-028..D-030; V-14/V-15 = ADR-0005 layout/no-highlighting rules.
- For T-8.x: the design-system text will only exist after U-2; T-8.1..T-8.10 must rely on what the current file already approves, T-8.11 stays blocked by U-2. If U-2 rejects a [Leva] item, re-plan the affected T-8.x task.
- pydf-tool's unused `$surface-accent` (`#2B2416`) is noted as a side remark only; not Leva's to fix.
- Reviewer fixes: P-2 fallback wording plural, P-5 cross-reference to "Convenzioni visive, voce 13", two overlong lines reflowed.

## 2026-11-22T04:49:08Z T-0.R Phase 0 review — DONE
- Review note `docs/design/leva-sh/reviews/phase-0.md`: RC 1–10 (most n.a. before Phase 1), T-0.R steps 1–3 confirmed by grep, findings F-1..F-10 all fixed.
- New arch rule `dev-code`: src may not use `spikes`, `tests` or `tools` (D-025 amended); three planted cases and a prefix trap pin it.
- R10 edits carrying D-029/D-030/D-031 into lower layers: T-1.1 `Example.danger`; T-4.1 `intent.ord`, `example.danger`, `add_intents` (ord = list index); T-4.3 fixture example with `danger`; T-4.4 intents by `ord`, `examples()` returns `danger`; T-5.1 `SearchResult.via`, `Searcher.nearest_names`; T-5.3 `Library.nearest_names`; T-6.4 copies `danger`.
- D-016 amended: the denylist has 47 distinct names (`softwareupdate` listed twice). D-029 amended: no synonym field in v1; a synonym is one more curated intent.
- Warning for T-1.1/T-3.1: `Example` only stores the `danger` text (non-empty, single line when set); the D-016 destructive-pattern check belongs to content validation (T-3.1).
- `diff -q` against the external design system was denied by the permission mode; identity checked by reading both files (119 lines each).
- Reviewer fixes: F-10 (writer for ordered intents, repo read-back and fixture example for `danger`), recorded in the note and in the D-029/D-030 amendments.

## 2026-11-22T21:18:39Z T-1.1 `leva.model`: errors and value objects — DONE
- `leva.model` = private `_errors.py` (`LevaError(message, hint=None)` + 7 subclasses, message never validated) and `_types.py` (`Origin`/`Kind` StrEnums, public Literal aliases `ExampleSource`/`Verification`/`NoteKind`, 5 frozen slotted dataclasses); 18 sorted re-exports. D-033 records the exact invariants.
- Name rule (non-empty, no `str.isspace()` char, so NBSP is rejected) on `Entry.name`/`section`, `Example.id`, `Subcommand.name`/`entry_name`. `Example.cmd`: non-blank, no `\r`, no trailing newline, `\` before every newline. `danger`/`Subcommand.source` non-blank; nothing else constrained.
- Warning for T-4.4 (repo): `Entry.kind`/`origin` must be enum members; convert SQLite strings with `Kind(value)`/`Origin(value)`, a plain str raises `ValueError`.
- Warning for T-3.1/T-6.x: model raises `ValueError` (programmer error); content validation must check YAML first and raise `ContentError("file:field: reason")`, or wrap the `ValueError` with `from exc`.
- Enum/Literal checks go through helpers typed `object`/`str` to dodge mypy `warn_unreachable`; reuse that pattern.
- Reviewer fixes: test factories typed as `Callable[..., ValueObject]` (dropped 9 `type: ignore[operator]`), immutability test now assigns every field.
## 2026-11-22T21:16:59Z T-1.2 `leva.placeholders` — DONE
- `parse`, `to_plain`, `names`, `problems` over one private `_Scanner` (single left-to-right pass feeds both segments and problems); `Segment` frozen/slotted, rejects empty text. 100% branch coverage.
- D-034 appended: a placeholder ends at the FIRST `}}` (inner `{{` and single braces belong to it); `\{{` is the only escape; `{{}}` stays literal; an unclosed `{{` makes the rest literal (backslashes in that tail are kept verbatim).
- Contract for T-3.1: `EMPTY_PLACEHOLDER`/`UNCLOSED_PLACEHOLDER` strings, source order, at most one unclosed (always last). `{{ }}` parses as placeholder `" "` AND reports "empty placeholder": content must reject it.
- For T-8.x / library: `parse` never raises; dedup (D-011) and `<name>` rendering (D-028) should consume `parse` segments, not re-scan.
- Hypothesis: use `exclude_characters`/`exclude_categories` (current names) and exclude category `Cs`.
- Reviewer fixes: split a misnamed unclosed test (inner `{{` case), added an unclosed tail with an escape, the total-input property now asserts invariants instead of "no exception".

## 2026-11-22T21:21:26Z T-1.3 `leva.paths` — DONE
- `LevaPaths(data_dir, config_file, log_dir)` frozen/slotted, `index_db = data_dir/index.db`; `resolve(env, home)` reads only `LEVA_HOME` from `env`, pure (`is_absolute` only, no `expanduser`/`resolve`/`exists`). 100% branch coverage.
- D-035 appended: empty `LEVA_HOME` = unset; relative (incl. `~/x`) -> `ConfigError("LEVA_HOME: not an absolute path: '<v>'", hint=...)`; relative `home` -> `ValueError` (checked first, even with `LEVA_HOME` set).
- Exports `LEVA_HOME_VAR`; `cli` (T-9.x) should use it when reading `os.environ` and pass `Path.home()` as `home`. Creating `data_dir`/`log_dir` is the caller's job.
- For T-1.5 (config): read `LevaPaths.config_file`; for ingest (D-022): derive `index.db.new`/`index.lock` from `index_db`, they are not on `LevaPaths`.
- Reviewer: approved without changes.
## 2026-11-22T21:40:00Z T-1.4 `leva.clipboard` — DONE
- `leva.clipboard`: `Clipboard` Protocol, `PbcopyClipboard(*, binary, timeout)`, `FakeClipboard(*, fail)` with `last`/`history`; one shared `_check_text` (empty or > 64 KiB UTF-8 → ValueError before any spawn). D-036 records the details. 100% branch coverage.
- `pbcopy` runs with a read-only env of only `LANG`/`LC_CTYPE` (`MappingProxyType`, never the process env), stdout/stderr at DEVNULL; `OSError`, `TimeoutExpired` and non-zero exit all map to `ClipboardError("clipboard unavailable")`, hint None, cause logged at DEBUG.
- For T-8.x: show `ClipboardError.message` verbatim in red; `FakeClipboard.fail` is mutable so a TUI test can flip it between copies. Callers must not pass empty text (ValueError is a programmer error): an example cmd that converts to "" cannot exist (model forbids blank cmd).
- Fake-binary tests need absolute tool paths (`/bin/cat`, `/usr/bin/env`, `exec /bin/sleep`) because the child env has no `PATH`; reuse for sources/manparse probes.
- Live test (`tests/live/`, `clipboard` marker) round-trips via pbpaste and restores text content only; it passed once on this Mac.
- Reviewer fixes: `UNAVAILABLE` made private (it was public but absent from `__all__`), env dict made read-only.
## 2026-11-22T21:23:43Z T-1.5 `leva.config` — DONE
- `LevaConfig(sections, extra_man_paths, extra_bin_dirs)` frozen/slotted with `__post_init__` invariants; `load_config(path, home)` reads → decodes → `tomllib` → unknown keys (sorted-first) → per-key helpers; `DEFAULT_SECTIONS = ("1", "8")`. 100% branch coverage.
- D-037 appended: exact error strings (`<file>: cannot read file | not valid UTF-8 | invalid TOML at line N`, `<file>:<key>[<i>]: <reason>`), hint `edit <path> or delete it to use the defaults`, canonical JSON for `digest()`.
- tomllib 3.11–3.13 reports `(at end of document)` without a line: N falls back to the text's line count.
- For T-9.x (cli): call `load_config(paths.config_file, Path.home())`; `home` must be absolute (ValueError otherwise). For T-6.x: pass `cfg.digest()` as `config_digest`.
- For T-2.2/T-2.3: extra paths are not deduplicated and not resolved (`..` and symlinks kept); discovery must dedup.
- Reviewer fix: `"~//man"` expanded to `/man` (`home / "/man"` drops `home`); now strips extra leading slashes, with a test. `_sections` only accepts lists, like `_path_list`.

## 2026-11-23T02:15:31Z T-1.R Phase 1 review — DONE
- Review note `docs/design/leva-sh/reviews/phase-1.md`: RC 1–10 over model, placeholders, paths, clipboard, config; 443 tests, every Phase 1 package at 100% branch coverage, 3 import contracts kept.
- F-1: `paths` filename constants made private `Final` (only `LEVA_HOME_VAR` is public). F-2: `PbcopyClipboard.copy` Pre/Post and `LevaPaths` Attributes documented.
- F-3 (R10, D-033 amended): T-3.1 must check the `Example.cmd` invariants before building `Example` (a YAML `|` block ends with `\n`, which the model rejects); T-4.4 converts stored strings with `Kind(...)`/`Origin(...)`.
- Kept on purpose: `config` loader repeats the `LevaConfig` invariants to produce `ConfigError` messages; the dataclass keeps raising `ValueError`.
- `tests/live/test_clipboard_live.py` not run in this review (real clipboard, not part of the gate).
- Reviewer: approved; only fixed the dates of the review note and the D-033 amendment to 2026-11-23.

## 2026-11-23T02:31:59Z T-2.1 `leva.sources` (A): SystemInfo, ExecutableScanner, origin mapping — DONE
- `leva.sources`: `SystemInfo.detect(*, sw_vers, timeout=5.0, machine=platform.machine)` (only `sw_vers` caller, read-only locale-only env), `origin_for` (pure, component-wise), `DEFAULT_BIN_DIRS`, `Executable`, `ExecutableScanner`. D-038 records the details. 100% branch coverage.
- Scanner: dirs deduplicated in `__init__` (first kept), every call rescans, sorted by (name, dir index), every duplicate yielded; symlinks unresolved in `path`, followed for the file/X_OK check; names failing D-033 skipped.
- For T-2.2: import `origin_for` from `leva.sources._origin` and `is_entry_name` from `leva.sources._names` (private, not re-exported); reuse the logger `leva.sources`.
- For ingest (T-6.x): the first `Executable` per name is the winner; pass `DEFAULT_BIN_DIRS + cfg.extra_bin_dirs` as-is (the scanner dedups).
- Tests: default macOS FS is case-insensitive, so fixtures never create names differing only by case.
- Reviewer: approved without changes.
## 2026-11-23T02:32:32Z T-2.4 `leva.manparse` (A): overstrike, stub detection, MandocRenderer — DONE
- `strip_overstrike` (regex `[^\n]\x08`, then lone backspaces), `read_man_source` (gz-aware, UTF-8 replace; OSError/EOFError/zlib.error -> `ManRenderError("cannot read man page: <path>")`), `stub_target` (first non-comment line decides, raw `.so` argument), `ManRenderer` port, `MandocRenderer`. 100% branch coverage.
- D-039 appended (placed after D-037; D-038 comes from parallel T-2.1).
- `MandocRenderer.render`: cwd = `path.parent.parent`, read-only env `LC_ALL`/`LANG`/`MANWIDTH`/`TZ` only; messages `mandoc failed | mandoc timed out | empty man page: <path>`, hint None; empty = fewer than 3 non-blank lines.
- For T-2.5: `render` returns overstrike-free text with the mandoc header and footer still present and columns untouched (headings col 0, bodies col 5); fixtures live in `tests/fixtures/man/src/*.1` (mdoc sample, man(7) legacy, stub + target).
- For T-6.2: catch `ManRenderError` per page and continue; call `stub_target(read_man_source(p))` before rendering and resolve the raw path against the man root yourself (D-005).
- Reviewer fix: extracted a `_recording` fake-mandoc helper in `test_manparse_render.py` (four copies of the same script tail); added that test file to the PLAN T-2.4 file list as the brief stated.
- Warning: `tests/unit/test_clipboard.py::test_both_classes_satisfy_the_clipboard_port` failed once during a gate run under parallel-worktree load and passed on rerun (fake pbcopy over the 2 s default timeout, likely). If it recurs, give that test an explicit larger timeout.

## 2026-11-23T02:38:34Z T-2.2 `leva.sources` (B): ManPageLocator and man dir discovery — DONE
- `leva.sources` adds `discover_man_dirs` (pure: manpath entries, then `/opt/homebrew/share/man`, `/usr/local/share/man`, then extras; relative dropped, dedup by `Path` equality, missing kept), `run_manpath(env, *, binary, timeout)`, `ManFile`, `ManPageLocator`. D-040 records the details. 100% branch coverage.
- `run_manpath` child env = `PATH`/`MANPATH` from the injected mapping + `LC_ALL`/`LANG=en_US.UTF-8`; spawn error, timeout, non-zero exit -> `IngestError("cannot list man directories: manpath failed")`; blank output is valid.
- `locate()` rescans each call, sorted by (name, section position, dir_index, file name); `ManFile.section` is the dir's section; symlink paths unresolved, mtime followed.
- For T-6.x: the first `ManFile` per (name, section) is the D-005 winner (stubs included). cli must pass `os.environ` to `run_manpath`, `cfg.extra_man_paths` to `discover_man_dirs` and `cfg.sections` to `ManPageLocator`.
- Not run in review: `make py311` (tool permission denied); checked by reading that a `PermissionError` from `Path.is_file` on 3.11 is caught by `_mtime_ns`.
## 2026-11-23T02:40:02Z T-2.5 `leva.manparse` (B): `parse_man` sections and NAME — DONE
- `ParsedMan(names, summary, sections, redirect_to=None)` frozen/slotted with D-041 invariants; `parse_man(text, *, name_hint)` total on any text, ValueError only for an invalid `name_hint`. NAME parsing in `_name.py` (`parse_name`, `is_name`, `MAX_SUMMARY`), splitting in `_sections.py`. 10 golden fixtures `tests/fixtures/man/parse_*.{txt,json}`, Hypothesis on arbitrary and mandoc-like text, >1 MB test. 100% branch coverage.
- D-041 appended (after D-039; D-040 comes from parallel T-2.2).
- For T-2.6: section bodies keep absolute rendered indentation (bodies at col 5, subsection lines at col 3, rstripped lines, blank edges trimmed); headings are `line.strip()`; a preamble or headingless page is a `DESCRIPTION` section; `sections` is never empty. The golden loader globs `parse_*.json` only.
- For T-6.x: `names` may not contain the man file name; ingest uses `ManFile.name` for the entry and sets `redirect_to` via `dataclasses.replace` from `stub_target`.
- Warning: the D-033 name rule is now implemented three times (`model._types`, `sources._names.is_entry_name`, `manparse._name.is_name`) because `leva.model` does not export it; a later cleanup could export one predicate from `leva.model` and reuse it.
- Reviewer: approved without changes.

## 2026-11-23T21:48:15Z T-2.3 `leva.sources` (C): ProbeRunner — DONE
- `leva.sources.ProbeRunner(allowlist, *, timeout=5.0, max_bytes=262_144)`: argv values with absolute `argv[0]` (ValueError otherwise), read-only copy of the allowlist; `run` spawns with `shell=False`, stdin devnull, the exact D-009 env + `HOME`, cwd = HOME = `<tmp>/leva-probe-*/home`, captures into files (not pipes), new session + `killpg(SIGKILL)` on timeout. D-042 records the details. 100% branch coverage.
- Exit status ignored (DEBUG log); text = stdout unless blank, else stderr, capped per stream in bytes then UTF-8-decoded with replacement, returned unstripped. Messages `probe not allowed|failed|timed out|output empty: <name>`.
- For T-6.4: build the allowlist as `{name: (str(first_executable.path), *help_probe.args)}`; catch `IngestError` per probe and continue. `run` keeps no per-call state, so concurrent calls from ingest workers are safe.
- For T-2.7: probe text may end with a newline and may contain U+FFFD.
- Not handled on purpose: a background grandchild of a probe that exits normally is not killed (only the timeout path kills the group); curated help probes do not daemonize.
- Reviewer fixes: the grandchild test now asserts the grandchild exits (kqueue `NOTE_EXIT`; before, it also passed with `proc.kill()` instead of `killpg`); tests whose script must write a file before the kill use a 3 s timeout (0.3/0.5 s failed under parallel-worktree load); ValueError tests match the messages.
## 2026-11-23T21:47:20Z T-2.6 `leva.manparse` (C): definition lists and builtins — DONE
- `definition_items(body) -> list[DefinitionItem(terms, description)]` in `_definitions.py` (base = minimal indent; consecutive base lines group; a blank line, a description line or an inline term closes the group; inline regex `^(\S.*?) {2,}(\S.*)$` on the stripped line) and `extract_builtins(parsed, heading)` -> sorted unique `BuiltinDoc(name, synopsis, summary, body)` in `_builtins.py`. D-043 records the rules. 100% branch coverage.
- For T-2.7: call `definition_items` on each matching section body and filter terms by the D-008 first-token regex; terms are stripped, descriptions dedented (nested lists keep their relative indent).
- For T-6.3: builtin entries use `BuiltinDoc.synopsis` as SYNOPSIS and `body` as DESCRIPTION; items with a blank description (bash intro paragraph) are skipped; the first item per name wins.
- Heuristic warning: base-indent prose with two spaces after a full stop parses as an inline term, and a multi-line base-indent paragraph becomes one term-only item (skipped by `extract_builtins`, but T-2.7 sees it and must filter).
- Reviewer fixes: inline term group 1 right-stripped (`"-a\t  x"` kept the tab); `BuiltinDoc.summary` rejects any `str.splitlines` break (`\x85` passed); `BuiltinDoc.name` reuses `_name.is_name` instead of a fourth copy of the name rule; tests added; `test_manparse_definitions.py` added to the PLAN file list.

## 2026-11-23T22:04:03Z T-2.7 `leva.subcmd`: extractors and merge — DONE
- `leva.subcmd`: `KnownPage(name, summary, synopsis)`, `SubcommandExtractor` port, `HyphenPageExtractor` (first two SYNOPSIS tokens must be `P s`), `SectionListExtractor` (full-match `(SUB)?COMMANDS|VERBS`, blank-description items skipped), `HelpTextExtractor(profile, text)` with `two-col`/`git-list`/`brew-commands`, `merge_subcommands`. D-044 records the rules; D-008 term filter amended to `[a-z][A-Za-z0-9_.-]*` (diskutil camelCase verbs). 100% branch coverage.
- `first_sentence` moved from `manparse._builtins._summary` to public `leva.manparse.first_sentence` (same behaviour); subcmd reuses it.
- For T-6.4: build `known` as `{entry.name: KnownPage(name, summary, synopsis_body)}` over all man-backed entries (`""` synopsis when absent); call `merge_subcommands([curated, probe, section, hyphen])`; curated `Subcommand.source` must be `"curated"`. The hyphen extractor iterates all of `known` per call (only a `startswith` per key).
- Known limitations: `bootstrap | bootout` yields only `bootstrap`; `info[rmation]` is dropped (not expanded); a two-col summary `(a) and (b)` loses the outer parentheses (literal "starts with `(` and ends with `)`" rule).
- Reviewer fixes: the 200-char cut test now asserts the exact cut text (it only checked `<= 200`); docstring for the `_probe` helper; ticked PLAN and wrote this entry (the executor had left both undone).

## 2026-11-24T02:50:28Z T-2.R Phase 2 review (RC + live sources smoke) — DONE
- Note `docs/design/leva-sh/reviews/phase-2.md`: RC 1–10, F-1..F-5 fixed. Live on this Mac: /usr/bin 934 executables, man1 1174 pages, 0 render failures; launchctl 20, ktrace 16, tailspin 8, diskutil 34 subcommands.
- F-1: the name rule is public once as `leva.model.is_name` (D-033 amendment); `leva.sources._names` is deleted. Use it for any new name check instead of a local copy.
- F-2: `ProbeRunner.run` wraps temp-dir/capture `OSError` as `IngestError("probe failed: <name>")`. F-3: `ParsedMan.summary` rejects every `str.splitlines` break. F-4: clipboard test helper timeout 10 s.
- F-5 (D-044 amendment): `SectionListExtractor` skips terms whose first token is `parent` and terms with a sentence end (`[A-Za-z0-9)\]][.!?](?:\s|$)`). Callers must pass the real parent name.
- For T-6.2..T-6.4: R10 facts added to the PLAN steps (stub check before render, per-page `ManRenderError`, builtins via `extract_builtins`, probe allowlist shape, merge order).
- For T-6.6/curated content: `a | b` alternatives keep only the first token and launchctl `LEGACY SUBCOMMANDS` is not scanned; curated content must supply `bootout`, `list`, `load`, ... if wanted.
- Not run: `make py311` (tool permission); 3.11 compatibility checked by reading.
- Reviewer round 1: CHANGES (F-5 wrongly "kept on purpose", mirror property test, note gaps); round 2: approved with note wording fixes only.

## 2026-11-24T03:13:13Z T-3.1 `leva.content` (A): schema types and validation — DONE
- `leva.content`: `CuratedCommand`, `ExampleSpec(.to_example)`, `VerifySpec` (read-only `bind`, unhashable), `HelpProbe(args, profile)`, `TldrPage(.to_examples)`, `TldrExample`, `ContentRecord`, `VERIFY_MODES`, `HELP_PROFILES` (own copy, test checks equal to subcmd), `TLDR_PLATFORMS`, `EXEC_DENYLIST`, `is_destructive`, `validate_command`. D-045 records messages, type strictness, tokenization and destructive rules. 100% branch coverage.
- For T-3.2: call `validate_command(data, file)` with the label `commands/<file>.yaml` (stem = name); it raises only `ContentError` (hint None). Cross-file example-id uniqueness, duplicate YAML keys and tldr cmd filtering (drop examples whose cmd breaks D-033 before building `TldrPage`) are the provider's job.
- For T-7.x (verify): `simple_commands` lives in `leva.content._policy` (private); exec denylist is checked on `cmd` and `setup` command words; `bind` holds exactly the placeholders of `cmd`.
- Known policy gaps (D-045 limitations): `sh -c '...'`, backticks, functions, aliases not seen; `command -v rm` is a false positive (`command` unwraps like a wrapper), so such an example needs a `danger` or a different form.
- Reviewer fixes: a quoted empty word `''` was treated as a separator (`rm '' x` emitted `('x',)`, `git push '' -f` was missed); `find ... \; -delete` was missed (the part after an escaped `;` now gets the find rule); `git push origin +main` is destructive; Hypothesis top-level replacement now covers every top-level key. D-045 text updated.

## 2026-11-24T03:21:14Z T-3.2 `leva.content` (B): providers, content_version, attribution, first real YAML — DONE
- `leva.content`: `ContentProvider` port, `CuratedYamlProvider(root)` (strict `SafeLoader` subclass rejecting duplicate keys, `.yml` rejected, cross-file example ids, all-or-nothing), `TldrSnapshotProvider(root)` (JSONL, exact keys, `platform` = file stem, osx replaces common), `content_version(root)`, `default_root()`, `attribution_text()`. D-046 records file rules, messages and the hash recipe. 100% branch coverage.
- First curated file `commands/ls.yaml` (8 examples: 5 exec, 3 static); notes checked against `mandoc -T ascii /usr/share/man/man1/ls.1`. `ATTRIBUTION.md` initial (the tldr section is T-7.2's).
- For T-6.x: ingest calls `CuratedYamlProvider(default_root())`, `TldrSnapshotProvider(default_root())`, `content_version(default_root())`; all raise only `ContentError`.
- For T-7.2: `tools/vendor_tldr.py` must write one JSON object per line with exactly `name`, `platform`, `description`, `examples: [{desc, cmd}]`, `platform` equal to the file stem, no duplicate names per file, and must add `tldr/SOURCE.json` (it feeds `content_version`). Invalid example cmds are dropped with a WARNING, not an error.
- For T-7.3/T-7.4: `ls-one-per-line` uses `stdout_regex: '^a\nb\n$'` (works with `re.search`, `match` or `fullmatch`); the `ls -l` example only checks `total` because macOS may add `@` (xattrs) to fresh files.
- Strictness note: YAML merge keys (`<<`) count as duplicates when an explicit key overrides a merged one; curated files should not use merge keys.
- Reviewer fixes: `ls-one-per-line` verify tightened from `stdout_contains: [a, b]` (always true) to an exact regex; D-046 JSON error wording made exact (a repeated key has its own message).

## 2026-11-24T23:08:15Z T-3.R Phase 3 review (RC) — DONE
- Note `docs/design/leva-sh/reviews/phase-3.md`: RC 1–10 ok; F-1..F-6 fixed. F-1: over-long YAML ints (>4300 digits) in messages shown as `<integer too large to show>`; F-2: YAML constructor `ValueError`/`RecursionError` → `<label>: invalid YAML`; F-5: `_policy._expand` iterative (deep wrapper chains leaked `RecursionError`); F-6: `ls-long` verify now `stdout_regex: '^total [0-9]+\n[^\n]* a\n$'` (old `stdout_contains: a` was vacuous).
- D-045 amendments: TEST-STRATEGY "distruttivo mai in exec" = D-016 denylist + D-030 `danger` + sandbox (exec of `rm` on a setup fixture allowed); known `is_destructive` gaps listed (`mv`/`cp`/`>` overwrite, `shred`, `truncate`, `git checkout .`, `sh -c`). D-046: lone surrogates pass validation (limitation).
- R10 edits: T-6.1 (`content_version(default_root())`), T-6.4 (providers, `to_example`, `to_examples`, `HelpProbe`), T-7.2 (exact JSONL format; `SOURCE.json` must change with any JSONL change), T-7.3 (`VerifySpec` fields), T-7.4 (export and reuse `simple_commands`), T-9.3 (both providers drain).
- For T-7.3: `stdout_regex` examples are written to hold under `re.search`, `match` and `fullmatch`; pick one and record it.
- Not run: `make py311` (tool permission); 3.11 compatibility checked by reading.
- Reviewer round 1: approved with F-5/F-6 fixed by the reviewer and the F-1 tests tightened to exact messages.

## 2026-11-24T23:25:00Z T-4.1 `leva.store` (A): schema, IndexWriter, open_readonly — DONE
- `leva.store`: `SCHEMA_VERSION` (1), `NewEntry`, `IndexWriter`, `open_readonly`; schema v1 in `migrations/0001_init.sql` loaded by `_schema.load_migrations` (`order_migrations` checks `NNNN_<slug>.sql`, numbers 1..n). D-047 records tables, messages and checks. Store branch coverage 99.1% (only the defensive `lastrowid is None` branch is uncovered).
- For T-4.2: writer state is `_entered` (bool, set once) and `_conn` (`sqlite3.Connection | None`, set by `__enter__`, cleared at the start of `__exit__`); `_connection()` raises `ValueError("index writer is not open")` and `_writing()` maps errors, so `finalize()` should run through `_writing()` inside the one transaction opened by `executescript("BEGIN;...")` (`isolation_level=None`: never call `conn.commit()`; `__exit__` sends `COMMIT`).
- For T-4.4/T-6.5: the example text column is `description` (not `desc`); child tables are keyed `(entry_id, ord)`; `entry.has_man`/`curated` are 0/1; `kind`/`origin` are enum values; `alias` has no `ord` (read it `ORDER BY alias`).
- For T-6.x (ingest): call each list method once per entry; a failed write leaves the rows of that call already accepted in the transaction (`executemany` is not atomic per call), so let `IngestError` propagate and remove the rolled-back `.new` file (it exists with `user_version` 0).
- Reviewer fixes: a lone surrogate in any text leaked a raw `UnicodeEncodeError` from writes; now mapped to `IngestError("cannot write index: ...")`, with tests for it and for a non-integrity `sqlite3.Error`; D-047 amended; inline test import moved to the top; ticked PLAN (`_schema.py` added to Files) and wrote this entry (the executor had left both undone).

## 2026-11-25T02:54:28Z T-4.2 `leva.store` (B): finalize, FTS and digest — DONE
- `IndexWriter.finalize(*, built_at) -> str` (refines DITS §9 `-> None`, D-048): fills contentless `search_fts` (rowid = entry id), `optimize`, writes `schema_version`, digest, `index_digest`, `built_at` (UTC, `isoformat(timespec="seconds")`), `ANALYZE`, `integrity_check`. Steps live in `_finalize.py` (`finalize_index`, pure `check_integrity(rows, path)`). No VACUUM. Store branch coverage 99.3%.
- After finalize every `add_*`/`set_meta` raises `ValueError("index writer is already finalized")`; a failed finalize leaves the writer unfinalized but FTS rows may be half-inserted: let the error roll the build back, never retry finalize.
- For T-4.3: call `writer.finalize(built_at=...)` inside the `with`, then exit; an unfinalized index has an empty `search_fts` and no `schema_version`/`index_digest`.
- For T-4.4: FTS columns `name` (name + aliases sorted, space-joined), `intents` (`\n`), `summary`, `body` (section bodies only, `\n\n`, no headings). Contentless: only `rowid` and `bm25()` are readable; rank with `bm25(search_fts, 10.0, 5.0, 2.0, 1.0)`, lower = better.
- For T-6.5: `build` passes `built_at=clock()` (timezone-aware, else `ValueError`); the return value is `BuildReport.digest`. The digest covers `schema_version` and every other meta key except `built_at`/`index_digest`, so `content_version` etc. written via `set_meta` before finalize are part of it.
- Reviewer: added a test that a `sqlite3.Error` inside finalize maps to `IngestError("cannot write index: ...")` and leaves the writer writable; ticked PLAN (`_writer.py` added to Files) and wrote this entry (the executor left both undone).

## 2026-11-25T03:02:24Z T-4.3 Fixture index factory (test support) — DONE
- `tests/support/index_factory.py`: `FIXTURE_JSON`, `FIXED_BUILT_AT` (2026-01-01 UTC), `FixtureEntry`/`FixtureData` (frozen; build variants with `dataclasses.replace`), strict `load_fixture` (unknown/missing keys and wrong JSON types raise `ValueError` naming entry and key), `build_fixture_index(target, data=None)`. Conftest fixture `fixture_index` -> `tmp_path/fixture-index/index.db`. 57 entries, build ~10 ms.
- For T-4.4/T-5.x/T-8.x: look ids up by key, never hard-code them. Keys worth testing: `echo` 1/macos (rank 0), None/zsh (1), None/bash (2); `cd` zsh (0) / bash (1); alias `[` -> `test`; `gzip` aliases `gunzip`, `zcat`; `grep` aliases `egrep`, `fgrep`; exe-only `bat` (homebrew, summary `""`, no sections); `sync` 1 (rank 0) / 8 (rank 1); man-only `git-commit`, `git-log` (kind manpage, path None).
- Curated (10): `chmod curl diskutil du find git grep ls rm tar`. `tar` intents in order `compress a folder`, `extract an archive`, `list archive contents`, `bundle files into one file`; D-011 pair `tar-create-gzip` (curated) vs `tar-tldr-1`; danger examples `rm-folder`, `diskutil-erase`. tldr-only: `ps` (3), `open` (1). `ls` related includes builtin `cd`.
- `find` DESCRIPTION has >=120 lines with a line >80 chars (D-027). `diskutil` subcommands: 4 `section` verbs with body + `eraseDisk` with source `curated`; `git`: `commit`/`log` (`hyphen`, entry_name set), `status` (`probe`).
- The fixture's D-005 rank test treats every origin other than `bash` as equal to `zsh`; T-6.5 should record its own origin order if it differs.
- Reviewer fix: the loader coerced values with `str()`/`bool()` and validated with `assert` (`"summary": null` became `"None"`, `"has_man": "false"` became True); now typed accessors raise `ValueError`, with parametrized tests. PLAN Files gained `tests/conftest.py`.

## 2026-11-25T03:10:32Z T-4.4 `leva.repo`: Repository — DONE
- `leva.repo`: `Repository(conn)` (owns the connection from `open_readonly`), `NameRow`, `FtsHit`, `IndexStats`, `FTS_WEIGHTS` (10, 5, 2, 1), `MAX_FTS_TOKENS` (32); private sanitiser `_fts.fts_query` (NUL counts as whitespace, every token quoted, `"` doubled). D-049 records orderings, messages and the sanitiser. Repo branch coverage 100%.
- For T-5.1: `NameRow(entry_id, name, section, kind, origin, summary, curated, aliases sorted, intents by ord)`, `names()` ordered `(name, rank, id)`. `fts` returns `FtsHit(entry_id, score=-bm25)`: higher is better, ordered by descending score then entry id. There is no prefix search in FTS (`arch*` and `arch` find nothing), so prefix/fuzzy matching must come from `names()`; `name:ls` is the phrase `name ls`, never a column filter; `git-commit` is a phrase.
- For T-5.3: `get_entry_by_id`, `explain` (`""` when not curated) and `close()` (idempotent) exist beyond DITS §10; unknown ids give `None`/`""`/`[]`. `get_entry` does not strip the name (`"ls "` is None) and a blank name is None.
- For T-7.3/T-9.3: `stats()` -> `IndexStats(entries, man_pages (has_man and not builtin), builtins, curated, examples, subcommands)`.
- Errors: every `sqlite3.Error` -> `IndexUnavailableError("index unreadable")`, a value the model rejects -> `"index corrupt: <table> row <entry_id>"`, both with hint `run leva --rebuild`.
- Reviewer: tightened the colon test (raw FTS5 does apply `name:`/`body:`/`summary:` filters on the fixture; sanitised queries return `[]`) and made the `close()` idempotence test assert the closed state; ticked PLAN (`_repository.py`, `test_repo_fts.py` added to Files).

## 2026-11-25T03:21:59Z T-4.R Phase 4 review (RC) — DONE
- Note `docs/design/leva-sh/reviews/phase-4.md`: RC 1–10 ok; F-1..F-6 fixed. F-1: lone surrogates made `fts` (`[]`) and `get_entry` (`None`) total via private `repo/_text.is_encodable`; F-2: `open_readonly` maps an `OSError` from `path.is_file()` (unsearchable parent) to `IndexUnavailableError("index unreadable: ...")`; F-3: `IndexWriter.__enter__` reads migrations before connecting (no leaked file/connection on `ValueError`).
- Tests added: digest recipe pin over every child table (F-4), `tests/integration/test_store_repo_roundtrip.py` (F-5, TEST-STRATEGY §4), hostile-alphabet Hypothesis property incl. surrogates/NUL, operator look-alikes (`NEAR/3`, `x OR`, curly quotes).
- Amendments: D-047 (F-2, F-3), D-048 (recipe pin, digest facts), D-049 (surrogate totality, integer args unguarded beyond `limit >= 1`, facts for later phases).
- R10 edits: T-5.1 (`NameRow`, `FtsHit.score` higher is better, no FTS prefix search), T-5.2 (writer + finalize + `Repository(open_readonly(...))`), T-5.3 (`get_entry_by_id`, `explain`, `close`, `meta()["attribution"]`), T-6.1 (fingerprint via `set_meta` before finalize, part of the digest), T-6.5 (`NewEntry`, ids by write order, remove stale/rolled-back `.new`), T-7.3/T-9.3 (`stats()` fields).
- For T-5.x: `get_entry` does not strip or split input; the library must. For T-6.5: `IndexWriter(path)` raises `ValueError` if the file exists.
- Reviewer round 1: approved; reworded the F-6 note again (the executor's text still implied `--color` is GNU-only; macOS `ls` accepts `--color=when`, GNU reads `-G` as `--no-group`). `make check` 1499 passed; `make py311` 1499 passed.

## 2026-11-26T22:56:36Z T-5.1 `leva.search`: Searcher — DONE
- `leva.search`: `Searcher(repo, *, weights=DEFAULT_WEIGHTS)`, `search(query, limit=50)`, `nearest_names(query, limit=3)`, `SearchResult(entry_id, name, section, kind, origin, summary, score, why, via)`, `MatchReason`, `Weights`, `DEFAULT_WEIGHTS`, `STOPWORDS`. Pure helpers in `_ranking.py`, the searcher in `_searcher.py`. D-050 records tiers (7000..1000, added `partial` 2000 below `summary`), sub-scores, bonuses, fuzzy (one token of 3..64 chars, WRatio >= 80 or OSA distance 1), tie-break `(name, names() position)`, `nearest_names`. Search branch coverage 100%.
- For T-5.2/T-5.3: `__init__` does no I/O; `names()` is read on the first call and cached for the Searcher's lifetime (build a new Searcher after a rebuild). `limit < 1` -> `ValueError("limit must be >= 1: <n>")`; `IndexUnavailableError` propagates. FTS is asked for `max(4 * limit, 100)` hits. The name and intent tiers are Python loops over `names()`: T-5.2 should measure them at a realistic name count.
- Gold mini (`tests/fixtures/index/gold_mini.json`, 30 queries, expect in the top 3): 30/30 on the fixture; no query swapped.
- Order facts: `echo` gives zsh, bash, then `/bin/echo` (builtin bonus); results can share a name, so the UI opens by `entry_id` (R10 line added to T-8.4).
- Warnings: `ls -la` (a command plus flags) finds nothing (key `ls--la`, fuzzy off for two tokens); D-012 query resolution in the library/TUI should strip flags before searching. A single token containing a name scores fuzzy 90 by WRatio containment (`name:ls` -> `ls`). FTS has no stemming, so `file` does not match `files`; curated intents should cover singular and plural phrasings.
- Reviewer fix: stopwords no longer reach the FTS AND query or the summary-tier check (on a real index nearly every summary contains `a`/`the`/`of`, which would lift almost every FTS hit into the summary tier, and `how do i ...` cut recall); a stopword-only query goes to FTS unchanged. Two stub tests added, D-050 amended, the odd-input test now bounds the `nearest_names` length. The executor had left PLAN unticked and this entry unwritten.

## 2026-11-26T23:05:50Z T-5.2 Search latency benchmark (NFR-2) — DONE
- `tests/integration/test_search_latency.py` (markers `integration` + `perf`): 3000 syllable-generated entries (150 curated with 4 intents, 60 zsh builtins, 120 exe-only, aliases on every 7th, 150–300 word DESCRIPTION over a 24-word vocabulary) written with `IndexWriter` + `finalize`, read via `Repository(open_readonly(...))`; build ~0.2 s.
- Measured on this Mac (200 distinct queries, nearest-rank percentiles): p50 1.5 ms, p95 2.8–3.1 ms, max 2.8–4.0 ms; warm-up (first call, loads `names()`) 9–12 ms. Assert is p95 < 100 ms (NFR-2 target 50 ms): large headroom for the Python name/intent loops at 3000 names.
- The body vocabulary is small, so every word query hits almost all documents: FTS cost here is worst case, not typical.
- Metrics go to `request.node.user_properties` (visible with `--junitxml -o junit_family=xunit1`), not the `record_property` fixture: under the default xunit2 family it emits a `PytestWarning` that `filterwarnings = error` turns into a test error.
- Reviewer fixes: intents were degenerate (150 curated entries shared 16 phrases, the 30 intent queries had 8 distinct values, the 40 word queries 24); intents now walk all 256 verb/noun pairs, partial intents drop the article, and `build_queries` asserts 200 distinct queries. Exe-only entries no longer coincide with builtins/curated entries. Added a sanity check that each exact intent phrase ranks an owning entry first. The executor had left PLAN unticked and this entry unwritten.
## 2026-11-26T23:03:20Z T-5.3 `leva.library`: Library facade — DONE
- `leva.library`: `Card` (DITS §12 fields + `summary`), `Library(repo, searcher)` with `search`, `nearest_names`, `card`, `open`, `open_result`, `open_subcommand`, `back`, `forward`, `trail`, `attribution`, `close`; `HISTORY_LIMIT = 50`. Pure helpers `example_key`, `merge_examples`, `subcommand_examples` in `_card.py`, private `History` in `_history.py`. D-051 records every rule. Library branch coverage 100%.
- For T-9.2: wiring is `repo = Repository(open_readonly(path)); Library(repo, Searcher(repo))`; `Library.close()` closes the repo (idempotent). After a rebuild build a new Searcher and Library (the Searcher caches `names()`).
- For T-8.4/T-8.5: preview with `card(entry_id)` (never records), open a result with `open_result(entry_id)` (resets history, D-028), navigate with `open(name)`/`open_subcommand(card, sub)`; breadcrumb = `search` + each `trail()` card's breadcrumb; lead line `Card.summary`. `back()`/`forward()` return `None` at the ends and do not move.
- For T-8.7: a synthesized subcommand card keeps the parent `entry` (so `entry.id` is the parent's), `explain` `""`, one `DESCRIPTION` section or none, examples filtered on a word boundary from the parent's merged examples.
- Warning: `open` is exact and case-sensitive and does not strip flags; D-012 query resolution (`ls -la`) belongs to the TUI/search side, not `open`.
- Reviewer: typed the test helper with `ExampleSource` instead of a `type: ignore`; ticked PLAN (`_library.py` added to Files) and wrote this entry (the executor left both undone). `make check` 1646 passed.

## 2026-11-27T01:10:20Z T-5.R Phase 5 review (RC) — DONE
- Note `docs/design/leva-sh/reviews/phase-5.md`: RC 1–10 ok; F-1..F-4 fixed. F-1: `Weights` accepted `exact=inf` and spreads near 1e18 (float spacing above ~1e15 collapses tiers into ties); now `exact <= 1e9` is required (`_MAX_TIER`). F-2: `Library` class docstring now lists `ValueError` for `limit < 1`. F-4: D-050 amendment names the PLAN T-5.1 lines it refines (the `partial` tier, the `(name, names() position)` tie-break).
- F-3 tests: largest bonuses never lift a result into another tier band (6 queries x 4 bonus splits), phrase > all words > partial over every `ord` incl. past `MAX_ORD`, Hypothesis totality of `search`/`nearest_names` and of `Library.open` over a hostile alphabet (NUL, lone surrogates, emoji, quotes), explicit hostile names for `open`. No production behaviour change besides F-1.
- Kept on purpose: `search(limit=10**30)` raises `OverflowError` from sqlite (D-049); distance-1 fuzzy on 3-letter queries (`cat` -> `cut`); `open` exact, case-sensitive, no flag stripping (D-012 resolution belongs to the TUI side, T-8.x).
- Gold mini 30/30 on the fixture, no query swapped. R10 edits: none (T-8.4/T-8.5/T-8.7 lines already match the code). Phase 6 ingest does not use `search`/`library`; T-8.x and T-9.2 rely on the T-5.1/T-5.3 entries above.
- Warning: the executor saw one failure of `test_sources_probe.py::test_timeout_kills_process_group_and_removes_temp_dir` under load (passed alone and in the reviewer's `make check`); quarantine it with a reason if it repeats.
- Reviewer round 1: approved; filled the baseline line of the note and recorded the reviewer `make check` (1687 passed, 11 deselected, coverage gate passed).

## 2026-11-27T01:33:17Z T-6.1 `leva.ingest` (A): fingerprint and staleness — DONE
- `leva.ingest` public API: `Staleness` (MISSING, VERSION_CHANGED, SYSTEM_CHANGED, FRESH), `Fingerprint(version_part, system_part)` (64 lowercase hex each, `meta()`), `dir_stat`, `compute_fingerprint`, `staleness(index_db, current)`, `META_VERSION = "fingerprint_version"`, `META_SYSTEM = "fingerprint_system"`. D-052 records both hash recipes and the `dir_stat` rules; `arch` is excluded.
- For T-6.5: `compute_fingerprint(*, leva_version, content_version, system, man_dirs, sections, bin_dirs, config_digest)`; write `fp.meta()` items with `IndexWriter.set_meta` before `finalize` (they enter `index_digest`). `IndexBuilder.fingerprint()` returns a `Fingerprint`, not a `str` (refines DITS §13).
- For T-9.x: `leva_version` is injected; `leva.cli` passes `leva.__version__` (ingest imports neither `leva` nor `importlib.metadata`).
- `staleness`: any `IndexUnavailableError` (missing, garbage, directory, wrong `user_version`, no meta table) -> MISSING; absent fingerprint keys (fixture factory index) -> VERSION_CHANGED; version checked before system. The connection is always closed.
- Reviewer round 1: approved; a failed entry stat now falls back to the running max instead of `0` (so it is really ignored when the directory mtime is pre-epoch), with a test; ticked PLAN and wrote this entry (the executor left both undone). Ingest branch coverage 100%.
## 2026-11-27T01:33:54Z T-6.2 `leva.ingest` (B): page pipeline — DONE
- `leva.ingest._progress`: `ProgressSink`, `CancelToken` (`threading.Event` fits), `CANCELLED = "build cancelled"`. `leva.ingest._pipeline`: `Page(man, parsed)`, `StubAlias(man, target_name, target_section)`, `PageSet(pages, aliases, skipped)`, `page_label`, `select_winners`, `resolve_stub`, `render_pages(files, renderer, progress, *, workers=8, cancel=None)`, `DEFAULT_WORKERS`, `MAX_FAILURE_RATIO`, `UNREADABLE`. D-053 records every rule. Not re-exported yet (T-6.5 does it).
- For T-6.3/T-6.5: `render_pages` calls `progress.phase("render", len(winners))` itself, one `advance` per winner, one `warn("<label>: <reason>")` per skip/failure; skips (stub target missing / points to itself) never count toward the 20% limit. Cancel raises `IngestError(CANCELLED)` after shutting the pool down with `cancel_futures=True`.
- Test fakes in `tests/support/ingest_fakes.py`: `rendered_page` (round-trips through `parse_man`), `FakeRenderer(texts, failing=, before_render=)` with `calls`, `RecordingProgress(on_phase=, on_advance=)` with `events`, `FakeCancel`.
- Warnings for T-6.3: a `StubAlias` names the target's (name, section), which may itself be a `StubAlias` (stub chain `a -> b -> c`) or a skipped/failed page, so catalog assembly must follow alias chains and drop aliases whose target has no entry. A stub to a losing duplicate (later-dir copy) aliases the winner of that (name, section). Two files with the same real path (symlinks) map to the first in locator order.
- PLAN said "random delays"; tests use `threading.Event` ordering instead (determinism rule), no sleeps.
- Reviewer: added a deterministic test for the worker-side cancel check (token set only for worker threads) that covered the last branch; ticked PLAN (`_progress.py`, `tests/support/ingest_fakes.py` added to Files) and wrote this entry (the executor left both undone). Ingest branch coverage 100% on the pipeline.

## 2026-11-27T06:04:38Z T-6.3 `leva.ingest` (C): catalog assembly — DONE
- `leva.ingest._catalog`: `CatalogEntry` (frozen, slots; curated fields empty by default; `key = (name, section or "", origin.value)`), `Catalog(entries, skipped)`, `rank_key(entry, position, *, use_curated=True)`, `assign_ranks`, `build_catalog(pages, aliases, executables)`, `ZSH_PAGE`, `BASH_PAGE`. D-054 records every rule. Not re-exported yet (T-6.5 does it). Ingest branch coverage 100%.
- Stub chains (`a -> b -> c`, the T-6.2 warning) are followed to the page at the end; a chain ending nowhere or a cycle is skipped as `stub target not indexed: <immediate target>`, in input order. This refines the brief's "target is itself a stub -> skipped".
- For T-6.4: set `curated` and the curated fields with `dataclasses.replace` (re-runs `__post_init__`; keep aliases sorted/unique), then re-run `assign_ranks` on the key-sorted entries so curated entries become rank 0. `parsed` is the `ParsedMan` of page entries (None for builtins and exe-only), to feed the subcommand extractors.
- For T-6.5: `Catalog.entries` is already in write order (ids 1, 2, 3, ...); `Catalog.skipped` is separate from `PageSet.skipped` and must be merged into the build report. The builtins of a name (section `""`) are written before its man entries.
- Warning: an executable whose name equals a builtin but has no man page (e.g. `/bin/test` without `test(1)`) gives no path anywhere: builtins never get a path (D-005).
- Reviewer round 1: approved without code changes; smoke-checked `build_catalog` on `tests/fixtures/man/builtins_zsh.txt`/`builtins_bash.txt` (15 entries, no error).

## 2026-11-27T06:12:51Z T-6.4 `leva.ingest` (D): enrichment — DONE
- `leva.ingest._enrich`: `NOT_INSTALLED`, `DEFAULT_EXTRACTORS` (section, hyphen), `Prober` (Protocol), `ProbeFactory` (`Callable[[Mapping[str, tuple[str, ...]]], Prober]`), `Enrichment(entries, skipped, curated)`, `probe_allowlist`, `known_pages`, `enrich`. D-055 records the 8-step order and every rule. Not re-exported yet (T-6.5 does it). Ingest branch coverage 100%.
- For T-6.5: `enrich(entries, *, curated, tldr, executables, probe_factory, progress, extractors=DEFAULT_EXTRACTORS)`; pass `probe_factory=ProbeRunner` (its constructor takes the allowlist); merge `Enrichment.skipped` into `BuildReport.skipped` next to `PageSet.skipped` and `Catalog.skipped`. `enrich` calls `progress.phase("enrich", n)` itself and one `advance` per entry; probe failures arrive as `progress.warn(<IngestError message>)`.
- `Enrichment.entries` keeps the input (key/write) order; ranks are recomputed so a curated entry is rank 0 of its name. The curated summary replaces the man summary, also in `KnownPage.summary` (so a hyphen subcommand pointing at a curated page carries the curated lead line).
- Target choice is exact name (+ section when set), no alias lookup: a curated command named after an alias only is reported as not installed.
- `tests/support/ingest_fakes.py`: `FakeProber(texts, failing=)` with `factory`, `allowlists`, `calls`.
- Executor round 2 had no Bash; the reviewer ran the tests and `make check`. Reviewer: replaced two `type: ignore`s in the test helpers with typed parameters (`VerifyMode`, explicit keyword fields); ticked PLAN (support file and D-055 added to the task) and wrote this entry. `make check` 1838 passed, 11 deselected, coverage gate passed.

## 2026-11-27T06:22:08Z T-6.5 `leva.ingest` (E): IndexBuilder.build — DONE
- `leva.ingest._builder`: `BuildReport`, `IndexBuilder` (keyword-only; `fingerprint()`, `staleness(index_db)`, `build(target, progress, *, cancel=None)`); `leva.ingest._lock`: `index_lock`, `LOCK_NAME`, `BUSY`; `NullProgress` in `_progress`. D-056 records constructor, build steps, meta keys, lock and error mapping. `leva.ingest` now re-exports the full public API (incl. `DEFAULT_EXTRACTORS`). Ingest branch coverage 100%.
- `sources`: new read-only `ExecutableScanner.dirs`, `ManPageLocator.dirs`, `ManPageLocator.sections`; the fingerprint reads them, so it always matches what is scanned.
- For T-6.6 / T-9.2: wiring is in PLAN T-9.2 Steps (D-056). `index.lock` sits next to the index and is never deleted; never put the index, the lock or tmp output inside a scanned dir (the system fingerprint hashes their mtimes). `clock()` must be timezone-aware.
- For T-8.9: cancel with a `threading.Event`; phases `scan`, `render`, `enrich`, `write`, `finalize` (`total` None for scan and finalize); a cancelled build raises `IngestError("build cancelled")` and keeps the old index. A busy lock is `IngestError("another leva is building the index", hint="wait for it to finish, then try again")`.
- Errors: every `OSError` of the build becomes `IngestError("cannot write index: <target>")` (chained, no hint); `ContentError`, pipeline/writer/lock `IngestError`s and `KeyboardInterrupt` propagate unchanged after `.new` is removed.
- Reviewer round 1: approved; removed a duplicated assertion in the interrupt-while-writing test; ticked PLAN (extra files and D-056 added to the task) and wrote this entry. Real-mandoc variant ran (not skipped). `make check` 1867 passed, 11 deselected, coverage gate passed.

## 2026-11-27T06:28:51Z T-6.6 Live ingest on this Mac — DONE
- `tests/live/conftest.py`: session fixture `real_index` -> `LiveIndex(path, report, wall_seconds)`, built into `tmp_path_factory`; logs system info, man dir count, the report and the first 20 skips. `tests/live/test_ingest_live.py`: module fixture `repo` (logs `stats()`), the 5 PLAN assertions (git/diskutil/launchctl parametrised). Numbers in `docs/design/leva-sh/reviews/ingest-live.md`.
- Headline (macOS 27.2.1 arm64, 7 man dirs): 3254 entries, 2654 man pages, 178 builtins, 1 skipped (`vidio2(1)` stub target missing), build ≈5 s, index 44.59 MB, 1264/1264 system executables resolve, summary share 0.9608, subcommands git 153 / diskutil 34 / launchctl 20. No ingest change and no threshold change were needed.
- Warning for T-6.R / T-7.5: the summary share margin is thin (104 blank of 2654). The blank pages have malformed NAME sections (name only, or no ` - ` separator, e.g. `assetutil(1)`), not a parser bug; a NAME heuristic in `manparse` would be a new rule (DECISIONS entry).
- For T-7.5: extend `test_ingest_live.py` (same `real_index`/`repo` fixtures); import `LiveIndex` only under `TYPE_CHECKING` (pytest loads `tests/live/conftest.py` as top-level `conftest`, a runtime import executes it a second time).
- Executor lost Bash after the first live run; the reviewer ran `make live` and `make check`, added the system/man-dir/`stats()` log lines, moved `assert rows` before the share division, made the conftest import type-only, and completed the note.

## 2026-12-03T15:30:00Z T-6.R Phase 6 review (RC + determinism + failure paths) — DONE
- Interactive session (no Ralph loop). Note `docs/design/leva-sh/reviews/phase-6.md`: RC 1–10 ok after fixes; F-1..F-5. The earlier unfinished attempt's test diff was applied, run and extended.
- F-1: `enrich(..., cancel=None)` checks the token before every probe and every entry (probes run serially with a 5 s timeout); one `check_cancel` in `leva.ingest._progress` replaces the two copies. D-055 amendment. F-2: `leva.ingest.BUSY` is public (D-056 amendment, R10 line in PLAN T-9.2).
- F-3/F-4 tests: writer `IngestError` unchanged, writer `OSError` -> `cannot write index` chained, lock contention keeps the old index, leftover `-journal` harmless, digest independent of workers/thread timing and clock, digest sensitive to config/version, hostile man pages through real mandoc (empty, binary, truncated gz, Latin-1, duplicate section, > 1 MB, multi-name), live rebuild with the same digest (`real_builder` session fixture).
- F-5: `test_timeout_kills_process_group_and_removes_temp_dir` not reproduced in 40 runs (15 idle, 25 under load); cause is the slow first exec of a new script on macOS (0.064 s vs 0.008 s warm, up to 0.9 s under load) racing the 3 s timeout. Fixed by running the fake once with `warm` before the timed run; no quarantine.
- For T-9.2: a busy lock is `IngestError` with `message == leva.ingest.BUSY`; with an existing index use it (TEST-STRATEGY §3). For T-8.9: cancel now also stops `enrich` between probes.
- `make check` 1881 passed, 19 deselected, ingest 100.0%, overall 99.9%; `make live` 19 passed.

## 2026-12-03T14:30:00Z T-7.1 Verify the tldr-pages licence (NB-3) — DONE
- Interactive session. Note `docs/design/leva-sh/spikes/NB-3-tldr-license.md`: latest release `v2.3`; `LICENSE.md` at the tag and the root `LICENSE.md` of `tldr-pages.en.zip` are identical (sha256 `826498c9...`): pages CC BY 4.0, `scripts/` MIT. CC BY 4.0 confirmed at v2.3; NB-3 marked resolved in DESIGN-STATUS.
- Warning for T-7.2 (D-057): the v2.3 assets were created 2026-12-03T10:28:28Z although the release is from 2025-03-07, so the tag does not pin the content. The pin is the sha256 of the converted zip (today `3372dba7...`, 3 431 467 bytes, 4 795 `common/` + 377 `osx/` pages); SOURCE.json also records the asset `updated_at`. PLAN T-7.2 gained that step (R10).
- Network: GitHub API (latest release), raw LICENSE.md at the tag, the en zip and `tldr.sha256sums`, into the scratch dir only.

## 2026-12-03T15:51:47Z T-7.2 Vendor the tldr snapshot — DONE
- Interactive session. `tools/vendor_tldr.py` (`--tag`, `--out`): release metadata -> zip -> `tldr.sha256sums` check -> convert -> validate with `TldrSnapshotProvider` in a temp dir -> write. Rules in D-058. Ran once on `v2.3`: sha256 `3372dba7...` (same bytes as T-7.1), asset `updated_at` 2026-12-03T10:28:28Z, 4 794 `common` + 376 `osx` pages (5 140 after the osx override), 22 877 examples, none dropped by the provider. Rerun is byte-identical.
- `src/leva/content/tldr/{common.jsonl,osx.jsonl,SOURCE.json,LICENSE.md}` (3.1 MB + 0.15 MB); ATTRIBUTION.md tldr section (tag, sha256, list of changes); NOTICE.md names tag and sha256; `tests/unit/test_attribution.py` keeps both in step with SOURCE.json.
- Live effect (throw-away build): 821 entries get 3 592 tldr examples; build about 6 s, 3 431 entries.
- For T-7.R / T-10.x: alias pages (`aa` -> `tldr yaa`) are vendored as published; their "View documentation for the original command" example is noise in Leva. A re-vendor that changes the output for the same zip must bump `CONVERTER_REVISION`.
- `make check` 1945 passed, 19 deselected, coverage gate passed; `make live` 19 passed. Tool coverage 94% (only `fetch_url`, `_today` and `__main__` uncovered: network).

## 2026-12-03T15:57:44Z T-7.3 `leva.verify` (A): sandbox and exec mode — DONE
- Interactive session. `leva.verify._sandbox` (`SANDBOX_PROFILE`, `Sandbox`, `prepare`, `run_script`) and `leva.verify._exec` (`VerifyResult`, `Verifier`); rules in D-059. A spike in the scratch dir measured the profile first (nested `sandbox-exec` works here).
- Tests (`tests/unit/test_verify_exec.py`, 42, real `sandbox-exec`, about 1.7 s): pass path, each check and its message, setup, literal bind, unbound placeholder before any file exists, HOME/cwd/TMPDIR inside the sandbox, minimal env, real HOME untouched, writes outside and to a neighbour example denied, /dev/null allowed, signal to the pytest pid denied, own children allowed, stdin /dev/null, TCP connect to a test-owned 127.0.0.1 listener denied (and accepted when unsandboxed, as a control), fail-closed without sandbox-exec, timeout kills the process group, fresh directory, min_macos, static -> ValueError. Mutation check: with the three deny rules weakened, the 5 security tests fail.
- For T-7.4: `Verifier.verify` raises `ValueError("verify mode static is not supported yet")` for static; add `_static.py` and dispatch there. `command` is unused by exec (noqa ARG002) and is meant for static lookups. `repo` is stored as `Verifier.repo`.
- `make check` 1987 passed, 19 deselected, verify 100%, coverage gate passed.

## 2026-12-08T22:46:43Z T-7.4 `leva.verify` (B): static mode, CLI and live suite — DONE
- `leva.content.own_arguments` (+ exports `Argv`, `simple_commands`); `leva.verify._static.StaticChecker` (one per `Verifier`, flag sets cached per program/subcommand); `_report` (jobs, `ModeStats`, line formats); `python -m leva.verify` (exit 0/1/2); `tools/build_index.py` (staleness-aware, `--force`) behind `make verify`; live conftest shares `make_builder`. Rules and detail strings in D-060; author guide `docs/CONTENT-GUIDE.md`.
- For T-7.5..T-7.7: `make verify CMD=<name>` builds `.cache/leva/index.db` when stale (~5.5 s; any YAML edit makes it stale), probe failures print as `warning:` lines. Static fails attached values (`-F,`, `-n5`, `-I{}`): write `-F ','`. Programs only on PATH with flags fail as `no documentation for <p>`. `--stats` today: 8 examples, exec 62.5%, static 37.5%, skip 0%.
- tldr static report (live, report only): 22 877 examples, 3 830 pass (16.7%) in 1.0 s; the top failures are uninstalled programs (`tldr` alias pages 526, `jj`, `aws`, `az`, `cargo`...), not checker errors.
- Reviewer fix: `tools.build_index.main` now builds the builder inside the `try`, so a `manpath`/`sw_vers` `IngestError` prints `error:`/`hint:` with exit 1 instead of a traceback (test added).
- Note: a skipped stub page appears twice in the build output (`warning:` from the progress sink, then `skipped`); harmless.
- `make check` green (2067 passed), `make live` 28 passed, `make verify CMD=ls` 8/8 pass and second run `index fresh`.

## 2026-12-08T23:01:15Z T-7.5 Curated batch 1: git, brew, diskutil, defaults, launchctl — DONE
- Five YAML files, 8 examples each: git 7 exec + 1 static (`clone`, network); brew, diskutil, defaults, launchctl 8 static each (exec denylist). Danger on `git reset --hard`, `diskutil eraseVolume`, `defaults delete`. No skips.
- Subcommands (live index): git 152 (hyphen), brew 110 (probe `brew commands`, 55 with a man summary), diskutil 35 (section), defaults 11 (curated, from the man page command list), launchctl 45 (probe `help`, two-col). Thresholds in `test_ingest_live.py` raised to git 20, brew 20, diskutil 15, defaults 8, launchctl 10.
- Reviewer fix: launchctl got `help_probe: {args: [help], profile: two-col}`. Without it the section extractor gave 20 names and missed `bootout`, `disable` (second name of `a | b` headings) and the whole LEGACY SUBCOMMANDS section (`list`, `load`, `unload`, ...), although the examples use them. Also tightened three notes/explain texts against the man pages (launchctl load/unload exit status, defaults "quit before writing", diskutil UUID advice).
- No git `help_probe`: `git help -a` with `git-list` adds guides and file formats (`attributes`, `hooks`, `format-pack`, `protocol-v2`, ...) as subcommands; hyphen pages already give 152 real ones. For T-7.R: `git-list` should stop at the guide/interface headings if git ever needs a probe.
- For T-7.R (extractor gaps, no code change here): section extraction ignores the second name of `name | name` headings and sections other than COMMANDS/SUBCOMMANDS/VERBS (launchctl LEGACY SUBCOMMANDS); brew `search` and the developer commands get no summary.
- `--stats`: examples 48, exec 12 (25.0%), static 36 (75.0%), skip 0 (0.0%). Batches 2–3 must bring exec back to >= 60% by T-7.7.
- `make verify CMD=<each>` 8/8 pass; `make check` green; `make live` green.
## 2026-12-08T23:04:51Z T-7.6 Curated batch 2: ls (extend), cd, pwd, mkdir, rmdir, rm, cp, mv, ln, touch, cat, less, head, tail, wc — DONE
- 14 new YAML files plus `ls.yaml` (its 3 static examples now exec: `-lh` prints ` 2.0K` for 2048 bytes, `-lt`/`-lhS` order proved with `touch -t`/`head -c` fixtures). Examples exec/static/skip: ls 8/0/0, cd 7/0/0, pwd 4/1/0, mkdir 7/0/0, rmdir 5/0/0, rm 7/0/0, cp 7/0/0, mv 7/0/0, ln 7/0/0, touch 7/0/0, cat 7/0/0, less 2/6/0, head 7/0/0, tail 5/2/0, wc 7/0/0.
- Static and why: `pwd-program` (machine path), less `-N`/`-S`/`-i`/`-p`/`-F -X`/`-R` (screen-only), `tail -f`/`-F` (never exit). No skip.
- `--stats` (cumulative, before T-7.5 merges): 103 examples, exec 94 (91.3%), static 9 (8.7%), skip 0 (0.0%).
- Target entries (D-055): `cd` without `section` lands on the zsh builtin; `pwd` without `section` lands on the `pwd(1)` executable (that is what `get_entry('pwd')` returns), so the card shows the curated text, but the examples run zsh's builtin.
- BSD behaviour found through checks: `cp -n` onto an existing file exits 1; in `zsh -f -c` `cd -` prints nothing (so `cd-previous` keeps `&& pwd`); `rm -i` with stdin `/dev/null` exits 0 and prints nothing on stdout (the prompt goes to stderr, EOF is not a yes).
- Reviewer fixes: cp explain (no "default permissions": cp uses the source mode minus umask) and `-c` note (no unsourced APFS space claim), ln explain (a `-s` source need not exist; relative link paths), cat note adds `-l`, pwd note (man page does not say `-L` needs an exported PWD), `pwd-program` reason, mv related `rename` -> `mkdir` (`rename` is not an entry on macOS).
- For T-7.R: nothing validates that `related` names exist as entries (`rename` passed `make check`); consider a live or content check. Note kinds are loose for less (`bsd-gnu`/`macos` notes describe GNU less in general); CONTENT-GUIDE could define the kinds more strictly.
- `make check` green (2067 passed), `make live` 123 passed, `make verify CMD=<name>` exit 0 for all 15.

## 2026-12-08T23:22:09Z T-7.7 Curated batch 3: find, grep, sed, awk, tar, zip, unzip, gzip, open, pbcopy, pbpaste, ps, kill — DONE
- 13 new YAML files. Examples exec/static/skip: find 8/0/0, grep 8/0/0, sed 8/0/0, awk 8/0/0, tar 8/0/0, zip 7/0/0, unzip 8/0/0, gzip 8/0/0, open 0/8/0, pbcopy 0/5/0, pbpaste 0/6/0, ps 0/8/0, kill 0/5/0. Danger on `find -delete`, `sed -i .bak`/`-i ''`, `tar -x` (3), `zip -d`, `unzip -o`, `gzip`/`gzip -d`, `kill -9`. No skip.
- Static and why: open/pbcopy/pbpaste/kill are on the exec denylist (D-016); every ps example, because the sandbox refuses the setuid `/bin/ps` (`zsh:1: operation not permitted: ps`, exit 127; checked by the reviewer with `ps -o pid,comm -p 1`), so even stable output (pid 1 is launchd) cannot run as exec.
- BSD facts used: `sed -i` always takes an extension; tar `-z`/`-j` ignored when reading (auto-detected); `find -mtime` accepts units; `ps -aux` means user "x"; grep documents no `-P`.
- Reviewer fixes: awk note claimed a single `|` or `.` given to `-F` needs escaping, but macOS awk (20200816) treats a one-character separator literally; note now shows a real regex use (`-F '[,;]'`). `unzip -n` and `unzip <archive> <entry>` gained a negative stdout regex proving `a.txt` was not extracted (files_exist alone could not tell). zip explain rephrased (".zip added when the name has no extension", per the man page).
- For T-7.R: note kinds remain loose (unzip's prompt note and awk's `-F` note are `macos`); in-place edits (`sed -i ''`) can only be checked by exit status since no content check exists after `cmd`.
- `--stats` (cumulative, with T-7.5 and T-7.6): examples: 238 / exec: 164 (68.9%) / static: 74 (31.1%) / skip: 0 (0.0%).
- `make verify CMD=<name>` exit 0 for all 13; `make check` green (2067 passed); `make live` 260 passed.

## 2026-12-08T23:39:16Z T-7.R Phase 7 review (RC + content sample self-review) — DONE
- Review note `docs/design/leva-sh/reviews/phase-7.md`: RC 1–10 ok, findings F-1..F-6, seed-7 sample of 10 examples all true against the macOS man pages (fixes only in neighbouring text). D-061.
- F-1: `pbpaste.yaml` never reached the index (alias of `pbcopy`, D-055 exact-name attach). Merged into `pbcopy.yaml` (ids `pbcopy-paste-*`); new live test `test_every_curated_command_is_attached_to_an_entry` (looks up with the file's `section`). Rule for T-10.x batches: a command without its own page gets no curated file.
- F-2: hand-written `danger` on overwrite/stop shapes D-045 does not detect (tar create/extract-to, cp -R/-p/-v, gzip -c > f, pbpaste > f, brew uninstall, launchctl bootout/kickstart -k). For T-8.x: cards will show these lines.
- F-4/F-5: mv explain (prompts on a non-writable destination), `ps -ef` "user id", brew `related` dropped `port` (not an entry).
- Not fixed, carried forward (note §Follow-ups): tldr alias pages (526 `tldr` static failures; filter = converter change + `CONVERTER_REVISION`, T-10.x), multiline `stdout_regex` anchors, `sed -i` only exit-checked, section extractor gaps (`a | b`, LEGACY SUBCOMMANDS), `git-list` guides, `related` names unchecked, loose note kinds.
- Numbers: `--stats` 235 examples, exec 69.8%, static 30.2%, skip 0.0%; live index 3431 entries, 32 curated, summary share 0.9626; tldr static 3 830 / 22 877 (16.7%).
- `make check` green (2067 passed, 258 deselected); `make live` 258 passed.

## 2026-12-09T00:20:00Z T-8.1 Theme and stylesheet — DONE
- `leva.tui.theme`: palette constants + read-only `PALETTE`, `STYLE_*` Rich styles (only `STYLE_SELECTED` bold, none sets bgcolor), `THEME` (exactly the S-1 Theme, built from the constants, name `leva`), `STYLESHEET` path. `leva.tcss`: S-1 CSS minus the demo rules, plus `.box` (body box) and `.option-list--option-disabled` in secondary. No deviation from S-1, no DECISIONS entry.
- For T-8.2+: colours only via `.box`/tcss rules or the `STYLE_*` constants in `leva.tui.theme`. Apps install with `register_theme(THEME)` + `self.theme = THEME_NAME` and `CSS_PATH = STYLESHEET`.
- New widgets with hard-coded `:ansi` rules (Input suggester or `-invalid`, DataTable, Markdown, ...) need explicit tcss overrides (S-1 rules); `test_theme.py` rejects any non-palette colour, any `background:` other than `ansi_default` and any non-`solid` border keyword.
- `test_theme.py` (17 tests): tcss parser checks; Pilot smoke test asserts Input border grey -> accent on focus, `.box` solid border, OptionList highlighted bold accent.
- Reviewer tidy: the smoke test queries the search input by id (the app has three Inputs).
- `make check` green (2084 passed, 258 deselected; tui coverage 100%).

## 2026-12-09T00:30:00Z T-8.2 Shared widgets: HeaderBox, FooterBar, StatusLine — DONE
- `leva.tui.widgets`: `HeaderBox` (border title `Leva`, `tagline` property), `FooterBar` (`─` rule + `format_keys` of `screen.active_bindings` with `show=True`, de-dup by action, cropped; refreshes on `bindings_updated_signal`), `StatusLine` (tones success/error/caution/hint as CSS classes, `report(exc)`, one-line normalisation, generation-guarded timer, `duration=0` = no auto-clear). `leva.tui.screens.LevaScreen` composes header, `#body`, status, footer (3 / 1fr / 1 / 2 rows). D-062.
- For later tasks: subclass `LevaScreen`, override `compose_body` only; use `self.status.report(exc)` for every caught `LevaError`; Pilot tests use `HostApp(lambda: Screen(...))` from `tests/support/tui.py` and `app.messages_of(Kind)` for posted messages; pass `status_duration=0` in tests that read the status line.
- Widgets use `markup=False`: commands with `[...]` render literally. Footer de-dup is by action name only, so a screen binding and a focused-widget binding with the same action name show once (first wins): give distinct actions distinct names.
- Reviewer tidy: clear-timer test now proves a stopped stale callback cannot clear a newer message; `LevaScreen.__init__` docstring.
- `make check` green (2113 passed, 258 deselected; tui coverage 100%).

## 2026-12-09T01:40:00Z T-8.4 SearchScreen and ResultList — DONE
- `leva.tui.screens.SearchScreen` (home: Recent + Start here; results; no match with nearest names), `leva.tui.widgets.ResultList` (`result_tag`, `result_prompt`, `Opened`/`Moved` with `control`), `leva.tui.messages.OpenCard`, `leva.tui.layout` (`MIN_COLS`, `MIN_ROWS`, `WIDE_COLS`, `is_wide`). `SearchResult` re-exported from `leva.library`. D-063.
- Rename: the current text is `SearchScreen.query_text` (a `query` property would shadow `DOMNode.query()`); the constructor keyword stays `query=`.
- Keys: down/up/pgdn/pgup/enter are screen `priority` bindings (the Input binds them itself and would hide them from the footer); `check_action` disables them while `#try` has the focus. Enter in the box goes to `action_open_highlighted`, not `Input.Submitted`; `ResultList.Opened` comes from clicks. T-8.5/T-8.6: a new focusable widget on this screen that needs Enter or arrows must be handled in `check_action`.
- For T-8.5: the preview goes into `#right` (hidden when no child shows; extend `_show_view`), listen to `ResultList.Moved`; `-wide` class on mount and resize, `-home` while the home state shows. For T-8.3: route `OpenCard`; use `focus_query`, `set_query`, `DEFAULT_DEBOUNCE`, `layout.MIN_COLS/MIN_ROWS`.
- Untracked scratch `tests/tui/test_dbg_tmp.py` (docstring only) left by the executor is not committed; `rm` was denied to both sessions, delete it by hand.
- `make check` green (2159 passed, 258 deselected; tui coverage 99.3%).

## 2026-12-09T01:31:00Z T-8.5 CardView, CardScreen, Overview tab, history — DONE
- `leva.tui.widgets.CardView` (`Crumb`, `is_own_card`, `crumb_labels`, `facts_line`, `TAB_IDS`/`TAB_TITLES`, `NOTE_ORDER`/`NOTE_LABELS`, `NO_CURATED_CARD`, `NO_SUMMARY`, `CRUMB_SEPARATOR`), `leva.tui.screens.CardScreen(library, card)`, `CardView#preview` in `SearchScreen`'s `#right`. D-064 (tab order per D-028, fallbacks, facts line, history and crumb semantics, preview loaded only when wide).
- Box titles/subtitles are set as `Content` (Textual parses plain strings as markup: `[curated]`, `[`). Tests read the subtitle back with `Content.from_markup(...).plain`.
- Preview: `_refresh_preview` runs on `ResultList.Moved`, on layout change and in `_show_view`; it caches the previewed entry id, never calls `Library.card` below 100 cols or outside the results state, and reports `LevaError` on the status line. `test_search_screen.py` unchanged.
- For T-8.6: mount the top-3 `ExampleList` right after `#explain` inside `#overview-body`; fill `TabPane#examples`; `CardScreen` and `SearchScreen` need the clipboard. With the preview focused, the screen's priority `down/up/enter` still drive `#results` (`check_action` only exempts `#try`); keep that in mind if example rows need arrows/Enter in the preview.
- For T-8.3: route `OpenCard(card)` to `CardScreen(library, card)`; the card must be the current card of `Library.trail()` (an empty trail would make `search` the current, unclickable crumb).
- Reviewer tidy: dropped `Text(no_wrap=True, overflow="ellipsis")` from note lines (Textual ignores it, but it suggested notes are cropped; every curated note is >70 chars) and added a regression test that a long note wraps fully; the preview error test now asserts the status message.
- `make check` green (2192 passed, 258 deselected; tui coverage 99.4%).

## 2026-12-09T01:46:07Z T-8.6 Examples tab and copy — DONE
- `leva.tui.widgets.ExampleList` (`example_prompt`, `TLDR_LABEL`, disabled label option skipped by the cursor, index → example table), `leva.tui.messages.CopyRequested`, `leva.tui._copy` (`copy_example`, `NO_SELECTION`), `CardView.selected_example`/`focus_content`, `c` binding on `CardView`, `NO_EXAMPLES`. D-065.
- For T-8.3: `CardScreen(library, card, clipboard, *, status_duration=...)` and `SearchScreen(library, clipboard, *, query="", ...)`; pass the clipboard from the composition root. Both screens handle `CopyRequested`.
- Focus: `CardScreen` mount calls `focus_content()` (Overview list); the T-8.5 test `test_card_screen_exposes_its_current_card_and_focuses_the_view` became `..._focuses_the_example_list` (only the focus assertion changed). `show()` and tab changes move the focus to the tab's list only when the focus is already inside the view.
- Warning (UX, check by hand in T-8.3/T-8.10): `Tab` from `#results` lands on the preview `CardView` itself; the next `↓` is still the screen's priority binding, so it moves the result and the refreshed preview then pulls the focus into its Overview list; the second `↓` moves examples. Brief-conformant but slightly surprising; revisit after real use.
- Reviewer tidy: `NO_EXAMPLES` re-exported from `leva.tui.widgets` and used in the test; `SearchScreen.check_action` docstring now names the preview example lists.
- `make check` green (2220 passed, 258 deselected; tui coverage 99.4%).

## 2026-12-09T02:04:45Z T-8.3 LevaApp shell, routing, narrow screen, help — DONE
- `leva.tui.LevaApp`, `StartTarget` (exported from `leva.tui`); `leva.tui._confirm.DoublePress`/`REBUILD_WINDOW`; `leva.tui.screens` `NarrowScreen` (`too_small`, `size_message`, `NARROW_TEXT`, `SHORT_TEXT`), `HelpScreen` (`KEY_GROUPS`, `filter_groups`, `NO_MATCH`), `ErrorScreen` (`from_error`). D-066; R10 hand-over lines added to T-8.7, T-8.8, T-8.9, T-8.10.
- Rounds 1–2 had an empty tree (the executor produced nothing); round 3 delivered the full brief.
- The app keeps the clipboard as `_copier` (`App._clipboard` is Textual's buffer). Kinds `query` and `card` route alike. Resizes are ignored until `on_mount` has pushed the start screens; `on_mount` runs the first size check.
- For T-8.9: the size guard pops `NarrowScreen` only when it is on top; if `_start_build` pushes an IngestScreen while the guard shows (`r r` works there), the guard stays orphaned below it. Push the ingest screen under the guard or re-sync the guard after the push.
- For T-8.7/T-8.8/T-8.10: `test_every_shown_binding_is_documented_in_the_help` requires every footer `key_display` of the search and card screens literally in a `KEY_GROUPS` key text.
- UX note: in `HelpScreen` the filter box always has the focus, so `?` types into it; only `Esc` closes help from the keyboard (the `?` toggle works only when nothing is focused). Revisit after real use.
- Reviewer tidy: `ErrorScreen.from_error` and the app pass `status_duration`; the `size_message` comment moved into its docstring; tests use `Pilot[int]` and `isinstance(binding, Binding)` instead of unexplained `type: ignore`; new test that `r r ? /` typed in the search box are text.

## 2026-12-09T02:34:36Z T-8.7 Subcommands and Related tabs — DONE
- `leva.tui.widgets` `SubcommandList` (`subcommand_prompt`, `SUBCOMMAND_NOT_FOUND`), `RelatedList` (`no_entry_message`), `CardView` `NO_SUBCOMMANDS`/`NO_RELATED` and `_TAB_CONTENT` focus map; `SearchScreen.ENTRY_NOT_FOUND`. D-067.
- `CardScreen`: Enter/click opens through `Library.open_subcommand` / `Library.open` and stays on the screen (history grows); `None` → error `subcommand not found` / hint `no entry for <name>`. Shared flow in `CardScreen._follow`.
- Preview: `SearchScreen._open_from_preview` calls `open_result` on the highlighted result first (trail `[parent, target]`), then posts `OpenCard(target)`; the parent goes to Recent. A missing target leaves the history reset to `[parent]` while the search screen stays (harmless: the next open resets it again).
- For T-8.8: add `"manual": "#manual"` to `CardView._TAB_CONTENT`; the manual widget must be hidden (`display = False`) when the card has no sections so the focus falls back to the view. Both new lists subclass `OptionList`, so `SearchScreen.check_action` already exempts them; a manual widget that needs arrows/Enter in the preview must be handled there too.
- `test_card_screen.py` unchanged. Reviewer tidy: test for the previewed entry vanishing (`open_result` → `None`), `check_action` docstring names the new preview lists; ticked PLAN and wrote this entry (the executor left both undone).
- `make check` green (2282 passed, 258 deselected; tui coverage ~99%). Warning: one reviewer `make check` run reported 2 failed tests (names not captured, parallel worktrees were running); the next full run, `make check` and `pytest tests/tui` were all green. Watch for a timing flake in the TUI suite under load and quarantine it per the rules if it recurs.
## 2026-12-09T02:35:05Z T-8.9 IngestScreen and rebuild flow — DONE
- `leva.tui.screens.IngestScreen` (`Finished`, `running`, `error`, `progress`, `cancel`), `leva.tui.screens.ingest` (`Builder` port, `ThrottledProgress`, `ProgressState`, `PhaseProgress`, `render_progress`, `PHASE_LABELS`, taglines), `LevaApp(..., system_changed=False, progress_interval=PROGRESS_INTERVAL)`, `SYSTEM_CHANGED_HINT`, `built_message`; `tests/support/tui.py::FakeBuilder`. D-068; R10 line under T-9.2 Staleness.
- Round 1 had only `FakeBuilder`; round 2 delivered code and tests but the executor could not run `make check` (Bash denied) and left it red (3× ruff ARG002, 1 mypy `unreachable`).
- Reviewer fixes: `# noqa: ARG002` with reason on the two `check_action` overrides and `ThrottledProgress.warn`; `_reroute` moved the resets into `_forget_routes()` (mypy kept `_home` narrowed to None across the awaited `_open_and_route`); docs (D-068, PLAN tick, R10 line) written by the reviewer.
- For T-8.10: `FakeBuilder(..., gate=threading.Event())` holds the build for a deterministic "Ingest progress" snapshot; pass `progress_interval=0` to `LevaApp` and release the gate (or quit: quit cancels and the fake stops within 10 ms). `IngestScreen` also takes `interval`/`clock` directly for a `HostApp` snapshot.
- For T-9.2: pass the real builder and `system_changed`; a busy lock (`leva.ingest.BUSY`) during the in-app build is shown as a failure line today; consider opening the existing index instead (TEST-STRATEGY §3).
- UX note: a rebuild resets Recent and the trail (fresh history); revisit after real use.
- `make check` green (2290 passed, 258 deselected; tui coverage 99.0%).

## 2026-12-09T03:01:16Z T-8.8 Manual tab — DONE
- `leva.tui.widgets` `ManualView` (line-API `ScrollView`, `inherit_bindings=False`), `manual_lines`, `NO_MANUAL`; `CardView` `_show_manual`/`_load_manual`, `_TAB_CONTENT["manual"] = "#manual-view"`; help group `manual`. D-069 (also refines UX.md §3.2/§5: no find-in-page in v1).
- Lazy: the lines are built only on Manual tab activation (`TabActivated` or `select_tab`); `show()` resets to unloaded/top. Each line is one cached `Strip` coloured with the widget's `rich_style` at load time (the tcss gives `ManualView` no focus/hover colour change; revisit if one is added).
- Reviewer fix: in the WIDE search preview the screen's priority `↑↓ pgup pgdn Enter` stole the keys from a focused preview `ManualView` (↓ moved the result and reset the preview to Overview); `SearchScreen.check_action` now disables them while the manual has the focus. New test `test_preview_manual_keeps_the_scroll_keys_from_the_result_list` (red before the fix). Also reflowed the `CardView` docstring.
- Test 12 resets through `CardView.show(tar)` directly rather than through the history; the mouse-wheel test posts `events.MouseScrollDown` (Pilot 8.2.8 has no wheel helper).
- For T-8.10: snapshot of the Manual tab = open a card, press `5`; long lines are cut at the pane width by design (scroll with `shift+→`).
- `make check` green (2334 passed, 258 deselected; tui coverage ~99%).

## 2026-12-09T03:22:29Z T-8.10 About screen and snapshot suite — DONE
- `leva.tui.screens.AboutScreen` (`about.py`: `about_text`, `CODE_LICENCE`, `CONTENT_LICENCE`, `UNKNOWN`, `NO_INDEX`), global `a` (toggle, no-op under the size guard, disabled while a build runs, text in inputs), `LevaApp(..., version=leva.__version__)`, `Library.meta()`/`stats()` and `IndexStats` re-exported from `leva.library`. D-070.
- Snapshots in `tests/tui/__snapshots__/test_snapshots/` (22 SVG): search results/home, card `git` tabs 1–5, ingest progress (held `FakeBuilder`), About, `index missing` error at 120x40 and 70x30; size guard at 50x20 and 80x10. The reviewer also read the About, search, ingest, card, error and narrow PNGs.
- For T-8.R (design-system checklist on every screen): footers are cut at the width (70x30 Card ends `? h`); the search-box footer lacks `? a q` (Textual hides app letter keys while the Input has the focus; UX.md §3.1 wants `a about`); the narrow-screen message is not in a box; the size guard footer lists keys that do nothing there; the Manual tab's horizontal scrollbar is a 2-row `$border` bar at 70x30; the ingest percent may render bold.
- For T-8.11: placeholder highlighting and the `>` marker will change the card and search snapshots; regenerate with `--snapshot-update` and review each changed SVG.
- For T-9.x: `about_text(version, meta, stats).plain` is ready for `leva --about`; the attribution collapses whitespace into one paragraph.
- Reviewer tidy: snapshot test `size` parameters typed `tuple[int, int]`; ticked PLAN and wrote this entry (the executor left both undone).
- `make check` green (2375 passed, 258 deselected; tui coverage 98.8%); `pytest tests/tui` green on a second run (304 passed, 22 snapshots).

## 2026-12-09T03:51:22Z T-9.1 `leva.cli`: arguments, exit codes, logging — DONE
- `leva.cli` exports `main(argv=None, *, runtime=None)` and `Runtime(env, home, stdout, stderr, interactive, run_app, clipboard)`; private `_args` (`Invocation`, `Action`, `parse_args`), `_logging` (`log_to_file`, `LOG_FILE_NAME`, `MAX_LOG_BYTES`, `LOG_BACKUPS`), `_runtime` (`run_app`, `AppRunner`), `_wiring` (`open_library`, `start_target`, `create_app`), `_main` (`NOT_INTERACTIVE`, `EXIT_*`). `about_text` re-exported from `leva.tui`; `[project.scripts] leva = "leva.cli:main"`. D-071; R10 lines under T-9.2 and T-9.3.
- Grammar is staged: only `[query...]`, `--about`, `--version`, `--help`; `REMAINDER` query, so options count only before the first query word; a leading `--` is dropped.
- For T-9.2: add `"rebuild"` to `Action` and `--rebuild` to the mutually exclusive group (`_invocation` currently derives the flag name from `about`/`version`: generalise it); `create_app` gains the builder and staleness; append `make_builder` to `Runtime` after `clipboard`. `_wiring` imports `Runtime` only under `TYPE_CHECKING`.
- For T-9.3: `doctor` runs inside `log_to_file` like `about`; `_dispatch` resolves paths for every non-version action, so keep the TTY check limited to `tui`.
- Reviewer fix: the `leva.cli` error log line now carries the traceback with the chained cause (`exc_info=True`, DITS §0 "details") and omits the hint when unset (was `(hint: None)`); tests assert both. Reviewer also ticked PLAN and wrote this entry (the executor left both undone).
- Manual: `uv run leva --help` (exit 0) and `uv run leva --version` checked; the `LEVA_HOME=$(mktemp -d)` `--about`/TTY runs were denied in Bash, covered by unit tests 12 and 15.

## 2026-12-09T04:12:37Z T-9.2 Composition root and headless rebuild — DONE
- `leva.cli.make_builder(config, env, *, bin_dirs, man_dirs, system, clock, content_root)` is the single D-056 wiring; `tools.build_index.make_builder(env)` delegates to it with `LevaConfig()` (`make verify` stays on the tool). `leva.cli._wiring`: `Builder` port, `BuilderFactory`, `ManDirs`, `NEEDS_BUILD`, `default_man_dirs`, `now_utc`, `configured_builder`; `leva.cli._rebuild`: `LineProgress`, `rebuild`; `Runtime.make_builder` (last field). D-072.
- `create_app` loads the config, makes the builder and maps the staleness to `needs_build`/`system_changed`; the TUI launch never builds outside the app. `leva --rebuild` always builds, stderr only, exit 1 on a busy lock (index untouched), 130 on Ctrl-C.
- For T-9.3: `doctor` can reuse `configured_builder(paths, runtime)` and `builder.staleness`; tests use `tests/support/cli.py` `FakeIndexBuilder(staleness, report=, error=, warnings=)` and `cli_harness(builder=...)` with `h.builder`/`h.configs`.
- Warning (T-11.1/T-9.3): the TUI launch now runs `manpath` and `sw_vers` before the app; if either fails the launch exits 1 even with a fresh index. Consider degrading to "open the existing index" there.
- Manual `LEVA_HOME=$(mktemp -d) uv run leva --rebuild < /dev/null` was denied in Bash for both executor and reviewer; the real wiring was exercised instead by `pytest -m macos_live tests/live/test_ingest_live.py` (11 passed, real builder through `leva.cli.make_builder`) and by the integration tests over real mandoc.
- Reviewer tidy: removed an unjustified `type: ignore` (factory typed `-> Builder`), test `man_dirs` fakes typed `Sequence[Path]`, smoke `settle` takes `Pilot[int]` (tests now pass `mypy --strict`); ticked PLAN and wrote this entry.
- `make check` green (2445 passed, 258 deselected). One earlier reviewer `make check` run failed in a snapshot comparison under parallel-worktree load (pytest-textual-snapshot diff path); `pytest tests/tui` alone and the rerun were green. Same TUI-under-load flake as noted in T-8.7: quarantine it if it recurs.

## 2026-12-09T06:39:57Z T-9.3 `leva doctor` — DONE
- `leva.cli._doctor`: `Check`, `format_check`, `collect_checks` (injectable `content_root`, `mandoc`, `pbcopy`, `man_dirs`, `python`, `connect`), `run_doctor`; `_args` parses `doctor [--offline]` as the first word with its own parser and a main-help epilog; `Invocation.offline`; `_main` dispatches inside `log_to_file`, no TTY check. D-073.
- Order: python, sqlite, content, versions (offline set, D-015), then config, mandoc, manpath, pbcopy, index, freshness (only when index is ok). Missing index and missing pbcopy warn; every other problem fails. Binaries are checked by file mode only (no subprocess in cli).
- Reviewer tidy: typed `_FRESHNESS` as `CheckStatus` tuples and dropped its `type: ignore`; the index test asserts the exact `Repository.stats()` counts; the TTY-less `main(["doctor"])` test asserts the online check order; ticked PLAN (the executor left it undone).
- Note: the `main(["doctor"])` tests (garbage index, no TTY) run the real `manpath` and `/usr/bin/mandoc` lookup, since `run_doctor` takes no seams; their assertions do not depend on the host's result.
- Manual run through a scratch script calling `main` with `LEVA_HOME` set to a temp dir (the `LEVA_HOME=$(mktemp -d) uv run leva ...` form is denied in Bash): offline 4 ok lines, exit 0; online 8 ok + `warn index: index missing ...`, exit 0 (`7 man dirs, 7 present`, 32 curated, 5140 tldr pages).
- Flakes: two reviewer `make check` runs failed in unrelated TUI tests (`test_manual_view.py::test_keys_scroll_the_page`, one `test_snapshots.py` case); both files green alone and the third full run green. Third task with TUI-under-load flakes (T-8.7, T-9.2): quarantine candidates for T-8.R/T-11.x.
- `make check` green (2476 passed, 258 deselected; `_doctor.py` 99% branch).

## 2026-12-09T07:25:05Z T-9.R Phase 9 review — DONE
- `docs/design/leva-sh/reviews/phase-9.md`: RC 1–10 ok; F-1 `_logging._QuietFileHandler` drops a record the log file cannot take (stdlib `handleError` printed a traceback on stderr over the TUI; D-071 amended); F-2 `tests/live/test_cli_live.py` (8 `macos_live` tests: `main` over the real builder in a temp `LEVA_HOME`).
- Numbers: rebuild 3431 entries, 32 curated, 1 skipped, ~8 s; index 56 MB; doctor ten `ok`; TUI-launch preparation (config, `manpath`, `sw_vers`, staleness) 0.050 s, so SYSTEM_CHANGED can stay before the first frame (input for T-11.1).
- Rework: the first approval (`2627f89`) failed the loop gate on `main` with an unchanged base; the reviewer's first `make check` here also failed in a TUI snapshot and pytest-textual-snapshot then crashed (`datetime.utcnow()` DeprecationWarning under `filterwarnings = error`), hiding the test name. F-3: `pyproject.toml` ignores that one warning, so the next flake names its snapshot and writes the diff report.
- Warning (T-8.R/T-11.x): TUI-under-load flakes now seen in T-8.7, T-9.2, T-9.3, T-9.R; quarantine the named test with a reason and an expiry when it recurs.
- Open: N-1 (`manpath`/`sw_vers` failure makes a fresh-index launch exit 1) for T-11.1; Phase 8 notes stay with T-8.R. The `LEVA_HOME=$(mktemp -d) uv run leva ...` shell forms stay unrun as processes (denied in Bash); covered through `main` by the live tests.
- `make check` green twice (2477 passed, 266 deselected; coverage gate passed); `make live` green (266 passed).

## 2026-12-09T08:53:44Z T-10.3 Batch 6: egrep, cut, sort, uniq, tr, tee, xargs, diff, cmp, comm — DONE
- Ten curated files, all 71 examples `exec`, none static or skip: egrep 8, cut 7, sort 8, uniq 8, tr 8, tee 5, xargs 7, diff 8, cmp 6, comm 6. `egrep.yaml` attaches to its own entry (`egrep.1` is a full copy of the grep page); no fallback, `grep.yaml` untouched.
- Cumulative `--stats`: 306 examples, exec 235 (76.8%), static 71 (23.2%), skip 0.
- Danger: `sort -o f f`, `tee` without `-a` (4 examples), `xargs rm`. Flags and note claims rechecked against the macOS pages (`cut -w`, `sort -h`, `diff -y`, `cmp -i 1:0`/`-l`, `comm -i`, xargs `-r`/`-I` with 5 replacements, tee unbuffered).
- Rework: the first approval (`f4a4355`, content identical to this commit) failed the loop gate on `main`. Cause is not the content: `make check` here failed 3 of 4 runs in rotating fixture-only TUI tests (`test_subcommands_related.py` x4, `test_manual_view.py::test_brackets_jump_between_sections`, `test_examples_copy.py` x2, `test_snapshots.py::test_card_tab[manual-70x30]` x2); plain `pytest` (no coverage) and `pytest tests/tui` alone were green, and a probe of the clean `main` tree passed once. The failures are key presses landing before a tab/focus change is applied (`assert None == 'rm -rf folder'` in the clipboard), i.e. a single `pilot.pause()` racing Textual's refresh under coverage tracing.
- For T-8.R/T-11.x (urgent, blocks the loop gate): stabilise the TUI tests (wait for the screen to settle after a tab switch, or apply the focus change synchronously) rather than quarantining single tests; the flaky set rotates across files.
- For T-10.R: for exact multi-line output, order fixtures so a rejected line precedes an accepted one, or a `^...$` regex can match from a later line.
- Acceptance: `make verify CMD=<each>` all pass; live attach test and `test_content_real.py` green; `make check` green on the fourth run.
## 2026-12-09T07:57:22Z T-10.5 Batch 8: gunzip, bzip2, xz, hdiutil, base64, shasum, md5, cksum — DONE
- Eight files: gunzip (7 exec), bzip2 (8 exec), xz (8 static: Homebrew, not on the sandbox PATH), hdiutil (8 static: exec denylist), bintrans (8 exec, the `base64` card), shasum (8 exec), md5 (8 exec), cksum (8 exec). Cumulative `--stats`: 298 examples, exec 211 (70.8%), static 87 (29.2%), skip 0.
- Round 1 found the brief's xz premise false: xz is indexed from `/opt/homebrew/bin` with its own page, so it got a file. D-074 records rule 1 (not installed: no file, `tree` for T-10.2) and rule 2 (Homebrew-only: static examples plus a `macos` note); `jq` is in `/usr/bin`, so it is not named there.
- Index facts: `bunzip2`, `bzcat`, `unxz`, `xzcat`, `zcat`, `gzcat`, `md5sum`, `sha256` are uncurated entries of their own (full-copy pages); `base64`, `uuencode`, `uudecode`, `b64encode`, `b64decode` are aliases of `bintrans`, and `sum` of `cksum`.
- Reviewer fixes: two `bsd-gnu` notes compared bzip2/xz with gzip, not BSD with GNU (bzip2's became `macos`, xz's moved into `explain`); `cksum -o 3` was described as the default CRC made explicit, but it is a different CRC, so `cksum-file` and `cksum-crc32` now pin the exact values for `hello` (3287646509 vs 907060870); cksum's summary names `sum` (D-061).
- For T-10.R: `macos` note kind still doubles as "checked against the macOS page" for behaviour that is not macOS-specific (bzip2 `.out`, cksum blocks, shasum `-c`), matching gzip.yaml; tighten the CONTENT-GUIDE definition or accept it there.
- Acceptance: `make verify CMD=<entry>` exit 0 for all eight; `pytest -m macos_live tests/live/test_ingest_live.py -k attached` passed; `tests/integration/test_content_real.py` 3 passed; `make check` green (2477 passed, 329 deselected). One reviewer run failed in `tests/tui/test_examples_copy.py::test_the_cursor_skips_the_tldr_label_in_the_examples_tab` and `test_snapshots.py::test_card_tab[examples-70x30]` under parallel load (fixture index, no YAML involved); both files green alone and the next full run green. Fifth task with TUI-under-load flakes.

## 2026-12-09T09:44:00Z T-10.1 Batch 4: more, file, stat, du, df, basename, dirname, realpath, readlink, mktemp — DONE
- Eight files, 61 examples: more 6 (2 exec, 4 static: screen-only options), file 8, stat 8, du 8, df 8, basename 8, realpath 7 exec; mktemp 8 (6 exec, 2 static: no-template and `-t` use `_CS_DARWIN_USER_TEMP_DIR` before TMPDIR, outside the sandbox). Skip 0.
- Twins (D-061): `dirname` lives in basename.yaml and `readlink` in stat.yaml (`.so` stubs). `more.1.gz` is a full copy of the less page, so `more` is its own entry with `more.yaml`; `less.yaml` untouched.
- Cumulative `--stats` on this branch: 430 examples, exec 337 (78.4%), static 93 (21.6%), skip 0.
- Rework: the first approval (`eea085a`, same content) failed the loop gate on `main` with an unchanged base (`df61395`); `make check` here was green twice, so the cause is the known TUI-under-load flake (T-10.3 entry), not this content.
- Reviewer fixes (round 1 of the first approval): `more -p /{{pattern}}` (more mode takes a less command, less page "COMPATIBILITY WITH MORE"); stat's readlink note and du's 512-byte note made `bsd-gnu`. This round: file's symlink note no longer calls file a GNU tool; du's note lists `--si` among the unit flags, as the page does. All note claims rechecked against the macOS pages (file `-i`/`-I`/`-L`/`-h`, du BLOCKSIZE, df `-T`/`-Y`/capacity/APFS, stat `readlink [-fn]`, mktemp `-t`/`-u`/0600).
- df asserts only the header and line shape (figures depend on the Mac); du asserts names and structure, never block counts.
- For T-10.R: a command run under a second name can change option meaning (less as more); CB should ask authors to check the page for an "invoked as" section when one binary serves two names.
- Acceptance: `make verify CMD=<entry>` exit 0 for all eight; live attach test passed; `tests/integration/test_content_real.py` 3 passed; `make check` green (2477 passed, coverage gate passed).

## 2026-12-09T13:10:00Z repair: TUI focus race under load — DONE
- Interactive session after the night run. Cause of the "TUI-under-load flake" (T-10.1, T-10.3, T-10.5, T-9.R entries): `CardView` moved the focus after a tab switch with `call_after_refresh` + `Widget.focus` (`call_later`), so a key or assertion right after the tab key could still see the old focus. Fix and rule in D-075: `select_tab` focuses synchronously with `Screen.set_focus`.
- Reproduced first: `tests/tui` alone green, under 10 `yes` busy loops red about every second run (`test_the_cursor_skips_the_tldr_label_in_the_examples_tab`, `test_copy_on_the_subcommands_tab_has_no_example_to_copy`, `test_brackets_jump_between_sections`, snapshots of the subcommands tab). A test-only fix (three `pilot.pause()` rounds per wait) was tried and rejected: still red under load.
- New tests in `tests/tui/test_examples_copy.py`: focus moves inside `select_tab` (red 3/3 without the fix), and `2 down c` in one press copies the second example.
- Under load after the fix: `tests/tui` 306 passed 4 runs out of 4.
- Left from the night: T-10.2, T-10.4, T-10.6 stopped at the usage limit (diffs in `.ralph/logs/1209-1131*-unfinished.diff`), stale branch `ralph/failed/T-10.1-1209092357` (T-10.1 merged later as `a92ee86`).

## 2026-12-10T21:42:30Z T-8.R Phase 8 review — DONE
- Interactive session. `docs/design/leva-sh/reviews/phase-8.md`, D-076. T-8.11 stays out (blocked by U-2).
- F-1 the help screen could not scroll (keys cut off at 120x40 and below); F-2 footers cut mid-word, now whole pairs only (`fit_keys`); F-3 dead keys in the size guard and error footers, size guard message now in a box; F-4 one-column scrollbars everywhere.
- New tests in `test_app_shell.py`, `test_widgets_chrome.py`, `test_manual_view.py`; the key tests were seen red without the fixes. Two new snapshots (`test_help`), nine updated (card at 70x30, error, size guard).
- Open for T-11.x: N-2 (no quit/help hint while the search box has the focus), N-3 (tab titles cut in the preview below about 125 columns), N-5 (`?` is text in the help filter).
- `make check` green (2485 passed, 461 deselected; tui 98.4%, overall 99.4%).

## 2026-12-10T22:38:19Z T-10.2 Batch 5: chmod, chown, chgrp, chflags, xattr, ditto, rsync, scp, tree — DONE
- Eight files, 59 examples: chmod 8 exec; chown 7 exec + 1 static (`sudo chown` to another user); chgrp 6 exec; chflags 5 exec + 2 static (`uchg`/`nouchg`: an immutable file would make the sandbox undeletable); xattr 7 exec (quarantine written and removed inside the sandbox); ditto 7 exec; openrsync 6 exec + 2 static (remote); scp 8 static (exec denylist). Skip 0.
- `tree` not installed: no file (D-074). `rsync` is a stub of `openrsync`: card in `openrsync.yaml`, commands typed as `rsync`, `scp` lists `openrsync` in related (D-061). Own user/group via `$(id -un)`/`staff`/`$(id -g)` binds, never a hard-coded name.
- Cumulative `--stats`: 489 examples, exec 383 (78.3%), static 106 (21.7%), skip 0.
- Reviewer fixes: chflags and xattr `bsd-gnu` notes called chattr and attr/getfattr GNU tools (they are Linux tools); chmod's umask rule is the same in GNU, moved from the `bsd-gnu` note to `explain`; ditto's explain said plain cp drops xattrs and resource forks (macOS cp keeps them, `-X` turns that off); chown's symlink note became `bsd-gnu` (GNU chown follows the link); `xattr-delete` regex now rejects the deleted name anywhere in the output.
- Index on this Mac: 3393 entries, 59 Xsan (`acfs.fs`) stubs skipped as "stub target missing", and the `brew` help probe timed out during `make verify`; neither touches this batch.
- For T-10.R: `macos` note kind still used for portable OpenSSH facts (scp `-P` vs `-p`, SFTP default), as in earlier batches.
- Acceptance: `make verify` / `leva.verify --command` all eight pass; live attach test passed; `tests/integration/test_content_real.py` 3 passed; `make check` green (2485 passed, 520 deselected; coverage gate passed).
## 2026-12-10T22:38:10Z T-10.4 Batch 7: paste, join, column, fold, fmt, nl, rev, printf, echo, jq — DONE
- Ten curated files, all 62 examples `exec`, none static or skip: paste 6, join 7, column 5, fold 5, fmt 5, nl 6, rev 5, printf 8, echo 7, jq 8. `printf.yaml`/`echo.yaml` carry `section: "1"` and attach to the program entries (live attach test); every exec example uses behaviour the zsh builtin and the program share (`printf '%s\n'`, `%-10s`, `%03d`, `%x`, `echo -n`). Danger only on `echo ... > file`.
- Cumulative `--stats`: 492 examples, exec 399 (81.1%), static 93 (18.9%), skip 0.
- Builtin finding: zsh `echo` interprets `\n`/`\t` by default (`-E` turns that off), bash's needs `-e`, `/bin/echo` documents only `-n` and `\c`; zsh `printf` adds `-v`, `%q` and evaluates numeric args as arithmetic, the program reads C constants. Both recorded as `zsh-bash` notes, checked against zshbuiltins(1), echo(1), printf(1).
- Reviewer fixes: `column-fill`/`-fill-across` regexes used `\s+`, which also matched one-name-per-line output, so the fill-order note was unproven (now `[ \t]+`); note kinds tightened (fold and nl `macos` notes were plain POSIX behaviour, moved into `explain`; rev now `bsd-gnu` on `tac` vs `tail -r`; join's unsorted-input note was `safety` without data loss, now `bsd-gnu` vs GNU's order check, and the example uses `sort -b -k1,1` as the page asks); printf's `macos` note reproduced the page's `hellon` example, rewritten; fmt's `bsd-gnu` note now names the real clashes (GNU `-s` split-only, `-c` crown margin, `-p` prefix, `-t` tagged).
- For T-10.R: `\s` in `stdout_regex` matches newlines; for column/space layouts use `[ \t]+`, or a one-per-line output passes too.
- Acceptance: `make verify CMD=<entry>` exit 0 for all ten; live attach test passed; `tests/integration/test_content_real.py` 3 passed; `make check` green (2485 passed, coverage gate passed).
## 2026-12-10T22:38:40Z T-10.6 Batch 9: top, killall, pkill, uptime, uname, sw_vers, sysctl, system_profiler, caffeinate, pmset — DONE
- Ten files, 70 examples, skip 0: top 8 static, killall 7 static, pkill 8 static, pmset 8 static (exec denylist / interactive), uptime 3 exec, uname 8 exec, sw_vers 6 exec, sysctl 7 exec + 1 static (`sudo sysctl name=value`), system_profiler 1 exec (`-listDataTypes`) + 6 static, caffeinate 2 exec (`-i`/`-dim` wrapping `printf done`) + 5 static (no command, timeouts, `-w`, `-u` turns the display on).
- Sandbox: `top -l 1 -n 5` is refused like setuid `ps` (`zsh:1: operation not permitted: top`, exit 127; reviewer reproduced it), so every top example is static. `pkill.1` is a full copy of the pgrep page and `pkill.yaml` attaches (no fallback); pgrep examples inside it pass the static check.
- Cumulative `--stats`: 500 examples, exec 364 (72.8%), static 136 (27.2%), skip 0.
- Reviewer fixes: `sysctl -d hw.memsize` prints no description on macOS, and the old regex `[A-Za-z]` matched only the echoed name; the example now uses `net.inet.ip.ttl` and requires text after `name: `. Note kinds tightened: killall's bsd-gnu note compared with System V, now names the psmisc letters that differ (`-s` signal vs dry run, `-I` ignore case vs confirm, `-r` vs `-m`); pkill's bsd-gnu note held page facts, now the `-a` difference (full command line on Linux, ancestors here) and the page facts moved to `macos`; caffeinate's `$!` note was `zsh-bash` though both shells agree, now `macos`. `caffeinate -dim` made exec.
- For T-10.R: many macOS sysctl variables have empty `-d` descriptions; an exec regex must prove the option's effect, not just match the echoed argument (check every `bind` value is not what the regex matches).
- Acceptance: `make verify CMD=<entry>` exit 0 for all ten; live attach test passed; `tests/integration/test_content_real.py` 3 passed; `make check` green.

## 2026-12-11T10:23:15+01:00 T-10.7 Batch 10: log, date, cal, time, sleep, which, whereis, type, env, crontab, lsof — DONE
- Interactive session, no Ralph. Eleven curated files, 69 examples, all pass `make verify`.
- Cumulative stats: 690 examples, exec 516 (74.8%), static 174 (25.2%), skip 0.
- `type` attaches to the zsh builtin entry, `which` and `time` to their man pages; the shell versions are explained in notes.
- `crontab` is static only (exec denylist); `log` is static only (slow, output depends on the Mac).
- `lsof` port examples are static; only `-p $$` runs in the sandbox.
- Attachment live tests green (11 passed); make check green (2485 passed, overall 99.4%).

## 2026-12-11T10:34:08+01:00 T-10.8 Batch 11: curl, ping, traceroute, netstat, ifconfig, networksetup, dig, nslookup, host — DONE
- Interactive session, no Ralph. Nine curated files, 53 examples, all pass `make verify`.
- Mostly static: seven of the nine are on the exec denylist (network). Only local `netstat` and `ifconfig` examples run.
- `netstat -an -p tcp` prints nothing when run by the verifier (cause unknown), so it is static.
- `nslookup -query=<type>` is only in `explain`: the static check reads `-query` as `-q` and the page has no such flag.
- Cumulative stats: 743 examples, exec 524 (70.5%), static 219 (29.5%), skip 0. Batch 12 is also network tools: expect exec to fall further (target >= 60%).
- Attachment live tests green (11 passed); make check green (2485 passed, overall 99.4%).

## 2026-12-11T10:44:46+01:00 T-10.9 Batch 12: ssh, ssh-keygen, ssh-add, sftp, nc, route, arp, scutil, openssl — DONE
- Interactive session, no Ralph. Nine curated files, 58 examples, all pass `make verify`.
- `ssh-keygen -R` is static: ssh-keygen finds the home through the user database, not `$HOME`, so it would look at the real `~/.ssh`.
- `openssl`: the only index entry is the Homebrew one (OpenSSL 4.1); the sandbox runs `/usr/bin/openssl` (LibreSSL 3.3.6), so the exec examples are proven on LibreSSL only. A `macos` note names both. Static `openssl enc` fails (`enc` is not an indexed subcommand), so encrypt/decrypt are exec with `-pass file:`.
- Cumulative stats: 801 examples, exec 535 (66.8%), static 266 (33.2%), skip 0.
- Attachment live tests green (11 passed); make check green (2485 passed, overall 99.4%).

## 2026-12-11T10:51:30+01:00 T-10.10 Batch 13: say, screencapture, plutil, osascript, mdfind, mdls, mdutil, softwareupdate, tmutil — DONE
- Interactive session, no Ralph. Nine curated files, 54 examples, all pass `make verify`. Only `plutil` and one `mdls` example run; the rest is on the exec denylist or opens the desktop.
- Cumulative stats: 855 examples, exec 542 (63.4%), static 313 (36.6%), skip 0.
- Gate run once together with T-10.11: live attach tests 11 passed, make check 2485 passed, overall 99.4%.

## 2026-12-11T10:51:30+01:00 T-10.11 Batch 14: dscl, spctl, codesign, security, xcode-select, xcrun, sips, textutil, qlmanage — DONE
- Interactive session, no Ralph. Nine curated files, 44 examples, all pass `make verify`.
- `sips` and `textutil` write through the system temp folder, which the sandbox forbids: their examples that save a file are static.
- Cumulative stats: 899 examples, exec 553 (61.5%), static 346 (38.5%), skip 0. The target is >= 60%: the next batches need mostly exec examples.
- Gate run once together with T-10.10 (same results).

## 2026-12-11T11:04:55+01:00 T-10.12 Batch 15: make, clang, cc, ld, lldb, otool, nm, strings, lipo — DONE
- Interactive session, no Ralph. Nine curated files, 38 examples, all pass `make verify`.
- `otool` is only an alias of the `otool-classic` page, so its file is `otool-classic.yaml` (D-061). `lldb` is static: it crashed in the sandbox.
- Cumulative stats: 937 examples, exec 587 (62.6%), static 350 (37.4%), skip 0.
- Gate run once together with T-10.13: live attach tests 11 passed, make check 2485 passed, overall 99.4%.

## 2026-12-11T11:04:55+01:00 T-10.13 Batch 16: python3, ruby, perl, swift, swiftc, xcodebuild, man, apropos, whatis — DONE
- Interactive session, no Ralph. Seven curated files, 34 examples, all pass `make verify`; `apropos` and `whatis` share the `man` page, so they are in `man.yaml` (D-061).
- `swift`/`swiftc` are static: the compiler writes its module cache outside the sandbox. `swiftc` and `xcodebuild` have no man page here, so any flag fails the static check: their examples use none and the options are in `explain`. Xcode is not installed on this Mac.
- Cumulative stats: 971 examples, exec 608 (62.6%), static 363 (37.4%), skip 0.
- Gate run once together with T-10.12 (same results).

## 2026-12-14T22:10:00+01:00 T-10.14 Batch 17 (builtins): alias, unalias, export, source, set, unset, read, trap, fg, bg, wait, history, jobs — DONE
- Interactive session, no Ralph. Thirteen curated files, 70 examples (57 exec, 13 static, 0 skip), all pass `make verify`. Every file attaches to the zsh builtin entry (checked in `entry`, `curated=1`).
- `fg` and `bg` are static only: job control needs an interactive shell. `jobs` and `wait` run: `sleep 1 &` works under `zsh -f -c`.
- zsh writes here-strings (`<<<`) to a temp file under `TMPPREFIX` (`/tmp/zsh`), which the sandbox forbids: the `read` examples use a pipe instead, which keeps the variable in zsh (a `zsh-bash` note says bash loses it).
- `history` runs after `print -s` adds entries; `history -20` is static (no events in a fresh shell). Static flags of `history` are checked against its own text ("Same as fc -l"), so flagged forms are exec or use `fc`.
- `zsh -f` has default aliases (`run-help`, `which-command`): exec checks on `alias` output must not expect an empty list.
- Cumulative stats: 1041 examples, exec 665 (63.9%), static 376 (36.1%), skip 0.
- Gate run once together with T-10.15: live attach tests 11 passed, `tests/integration/test_content_real.py` 3 passed, make check green.

## 2026-12-14T22:25:00+01:00 T-10.15 Batch 18 (builtins): pushd, popd, test, setopt, unsetopt, autoload, typeset, local, return, exit, eval, exec, ulimit, umask — DONE
- Interactive session, no Ralph. Thirteen curated files, 62 examples (59 exec, 3 static, 0 skip), all pass `make verify`.
- `local` has no file: a curated file without a section attaches to the lowest-rank entry, here `local(8)` (Postfix). Its example (`local x=inside` in a function) and a `zsh-bash` note are in `typeset.yaml`. A real `local` card needs an origin selector in the attach rule (D-055): not done, open for the user.
- `test.yaml` carries `section: "1"` and attaches to `test(1)` (as `echo`); the exec examples run the zsh builtin, which a note explains.
- `autoload -Uz compinit && compinit -u -D` runs in the sandbox; `zmv` renames fixtures (danger). `ls -l` permission strings are matched with `[@+ ]` after the mode, the sandbox files can carry extended attributes.
- YAML reads a bare `true`/`false` in `related` as booleans: quote them.
- Cumulative stats: 1103 examples, exec 724 (65.6%), static 379 (34.4%), skip 0.
- Gate run once together with T-10.14 (same results).

## 2026-12-14T23:15:48+01:00 T-10.16 Batch 19: whoami, id, groups, sudo, su, w, who, last, passwd, tput, clear, stty, script — DONE
- Ralph round 1 approved. Thirteen curated files, 79 examples (27 exec, 52 static, 0 skip), all pass `make verify`; each file attaches to its own entry (`sudo` section "8").
- `sudo`, `su`, `passwd` are static only (exec denylist). `stty`, `tput cols`, `clear` need a tty or `TERM`: static, except `tput -T <type> ...` and `TERM=xterm clear | od -c`, which run.
- `script` cannot run in the sandbox: `openpty: Operation not permitted` (checked by the reviewer). `last` output depends on the Mac's login history: static.
- Reviewer fixes: replaced `sudo -D dir cmd` (needs `CWD=*` in sudoers, not the macOS default, so it fails) with `sudo ls /var/root`; reworded notes in su, passwd (Linux -l/-u mean lock/unlock), last, stty, id to match the pages.
- Cumulative stats: 1182 examples, exec 751 (63.5%), static 431 (36.5%), skip 0. Exec share is falling: T-10.17 (dd, od, seq, bc, ...) should be mostly exec.
- Gates: live attach tests 11 passed, `tests/integration/test_content_real.py` 3 passed, make check green (2485 passed, overall 99.4%).

## 2026-12-15T14:49:03+01:00 repair: zip intent for "compress a folder" — DONE
- Interactive session, no Ralph. `zip.yaml` gains the intent `compress a folder`; the query now gives `tar` first and `zip` second (D-029), before it `zip` was not in the top 8. No code change. This unblocks T-10.18.
- Below them the query still lists cards that only share the word "folder" (`popd`, `pushd`, `cd`, `export`): T-10.18 may tune `Weights` or intents, never the queries.
- First run on macOS 27.3: make verify CMD=zip 7 passed, make live 1213 passed, make check green (2485 passed).

## 2026-12-15T14:56:18+01:00 T-10.17 Batch 20: dd, hexdump, xxd, od, bc, expr, seq, yes, true, false — DONE
- Interactive session (two Ralph starts were stopped by the user; `dd` and `hexdump` come from that executor, reviewed here). Ten curated files, 54 examples (53 exec, 1 static, 0 skip), all pass `make verify`; all attach to the section 1 programs.
- `true`/`false` carry `section: "1"` and quoted names (YAML booleans). `od` pads its last line, so its regexes end with `\s*\Z`.
- Cumulative stats: 1236 examples, exec 804 (65.0%), static 432 (35.0%), skip 0.
- Live attach tests 11 passed; make check green (2485 passed), on macOS 27.3.

## 2026-12-15T15:01:54+01:00 T-10.18 Live gold set (50 queries) — DONE
- Interactive session, no Ralph. `tests/live/gold_queries.yaml` (50 queries written before measuring) and `tests/live/test_gold_set.py` (well-formed set; top-3 share >= 90%).
- First run 43/50; after adding everyday wordings to the intents of five cards 48/50 (96%). Control set of 30 unseen queries: 27/30. Details and the two known misses in D-077.
- make live 1269 passed; make check green (2485 passed).

## 2026-12-15T15:10:57+01:00 repair: plain man pages win over suffixed ones — DONE
- Interactive session, no Ralph. In a normal shell `passwd` and `cmp` showed the Homebrew OpenSSL pages (`passwd.1ssl`), because Homebrew comes first in `manpath`. `ManPageLocator.locate` now puts plain pages first (D-078). `make` hid the bug by setting `MANPATH`.
- The new unit test failed before the change. Live suite from the plain shell 1269 passed (2 failed before); make check green (2486 passed).

## 2026-12-15T15:10:57+01:00 T-10.R Phase 10 review — DONE
- Interactive session, no Ralph. Review note `reviews/phase-10.md`: 198 curated, 1236 examples all verified, exec 65.0%, skip 0, gold set 96%.
- Fixed: seven `rm`/`rmdir`/`touch` checks that matched any output, one loose `diff` regex; CONTENT-GUIDE gains the batch lessons. Open: F-6 (`local`), F-7 (ranking).
- Gates: live suite 1269 passed; make check green (2486 passed). Next: T-11.1.

## 2026-12-15T15:22:49+01:00 T-11.1 Startup performance — DONE
- Interactive session, no Ralph. `tools/bench_startup.py` and `tests/integration/test_startup_perf.py` (marker perf, Apple Silicon only). Median 276-281 ms over the real index: budget met without code changes, about 20 ms of margin (D-079).
- make check green (2492 passed). Next: T-11.2.

## 2026-12-15T15:33:20+01:00 T-11.2 Robustness edge cases — DONE
- Interactive session, no Ralph. Non-UTF-8 pages, pages over 1 MB, repeated placeholders, long commands and the build lock were already covered (`test_hostile_man_pages_never_abort_the_build`, `test_examples_copy.py`, `test_lock_contention_*`). Added: resize walk, stray clicks, missing pbcopy in the app, SQLite disk full, Ctrl-C and two instances on real processes.
- No code change needed. make live 1271 passed; make check green (2513 passed). Next: T-11.3.

## 2026-12-15T15:33:22+01:00 T-11.3 Packaging checks — DONE
- Interactive session, no Ralph. `tests/integration/test_packaging.py` (15 tests) over a copy of the package sources, built offline. No packaging change needed.
- make check green (2513 passed). Next: install on the user's Mac (requested by the user on 2026-12-15), then T-11.4.

## 2026-12-15T15:42:24+01:00 repair: Overview scrolling — DONE
- Interactive session, no Ralph. The user asked to install leva on this Mac today: `uv tool install` from the repo with the locked versions; `leva doctor` all ok, first run builds 3433 entries in 8 s. The installed app in an 80x24 terminal showed the two Overview scrolling bugs fixed here (D-080).
- make check green (2516 passed). Next: T-11.4.

## 2026-12-15T15:54:38+01:00 T-11.4 CI workflow and Python 3.11 — DONE
- Interactive session, no Ralph. `ci.yml` (manual only) and its test; the workflow has never run on GitHub (U-6). `make py311` found that the benchmark measured uncompiled modules (`PYTHONDONTWRITEBYTECODE=1` in the shell); fixed, 250 ms on both versions (D-079).
- `snapshot_report.html` had been committed by mistake in `489fcde`: removed and ignored.
- make py311 and make check green (2520 passed each). Next: T-11.5.

## 2026-12-15T15:58:29+01:00 T-11.5 Documentation — DONE
- Interactive session, no Ralph. README rewritten for an installed 0.1.0 (not released), LICENSE-CONTENT path wording, `tests/unit/test_readme.py` keeps options, keys and the curated count current.
- make check green (2528 passed). Next: documentation check by the morasca agent (requested by the user), then T-11.R.

## 2026-12-15T16:09:08+01:00 T-11.R Phase 11 review — DONE
- Interactive session, no Ralph. Review note `reviews/phase-11.md`; documentation audit by the morasca agent (read-only), its findings verified and fixed. New D-081.
- make check and make py311 green (2528 passed each). Next: T-FINAL.

## 2026-12-15T16:09:11+01:00 T-FINAL Full quality gate — DONE
- Interactive session, no Ralph. All eight steps pass, see `reviews/final.md`. Only T-8.11 (U-2) and the [USER] tasks are open; steps 1-7 run again when T-8.11 is done.

## 2026-12-15T16:34:25+01:00 repair: list rows cut, not wrapped — DONE
- Interactive session, no Ralph. Asked for by the user. The old test checked the `no_wrap` attribute, which Textual ignores; the new ones read the painted rows. D-063 amended; the README screenshots still show the wrapped rows.
- make check green (2531 passed).

## 2026-12-15T20:48:13+01:00 repair: a calmer screen (D-082) — DONE
- Interactive session, no Ralph. Asked for by the user after the first use of the app; decisions in D-082.
- The tests of the tabs inside the preview were removed with the feature. The README screenshots still show the old screen.
- make check green (2538 passed); gold set 48 of 50.

## 2026-12-15T21:03:59+01:00 curated cards for programming (D-083) — DONE
- Interactive session, no Ralph. Asked for by the user; list of the cards and what was left out in D-083.
- make check green (2538 passed); live suite green (1455 passed); gold set 48 of 50.
- Open: tools in ~/.local/bin and ~/.bun/bin (uv, bun) are not indexed (D-004), so they cannot have a card.

## 2026-12-15T21:20:42+01:00 home folder commands, uv and bun (D-084) — DONE
- Interactive session, no Ralph. Asked for by the user; D-084 amends D-004 and D-083.
- make check green (2549 passed); live suite green (1471 passed). The Homebrew links of an Intel Mac are covered by a unit test only.

## 2026-12-17T22:48:01+01:00 plan: phases 12 and 13 — DONE
- Interactive session. Asked for by the user: full test of the app before releasing 0.1.0. Phase 12 is the release (review, facts, end-to-end, visual, documents, gate); Phase 13 (git cards) is optional and comes after the gate.
- The help texts of npm, npx, mvn, docker, docker-compose, kubectl, gh, bun, node, pip3, gem, bundle, psql and java/javac/jar may be read as listed in the loop permissions: `<tool> --help`, and `<tool> help <cmd>` where the tool has it. Forms like `docker run --help` are denied: use `docker help run`.
- The user publishes: no tag and no release from the loop.

## 2026-12-17T23:20:02+01:00 T-12.1 Strict review of the commits after T-FINAL — DONE
- Review note `reviews/phase-12.md` (T-12.1 section), findings F-1..F-10. Three real defects fixed, each with a test that fails without the fix: F-1 a weak result opened from behind "more" hid in Recent (`_remember` stores it with `weak=False`); F-2 a `/usr/local` link that cannot be resolved aborted the build (3.11 `RuntimeError`, 3.13 `OSError`); F-3 a subcommand card without a body pointed to the hidden Manual tab.
- D-082 and D-084 amended (no new number). Two coverage gaps closed (F-5 tab fallback, F-6 tab keys inert in the preview).
- Not fixed, noted: `tldr_summary` cuts at `e.g.` (F-4, no installed entry affected), float `==` in `_is_weak` (F-8).
- Warning for T-12.R: the F-2 real-loop tests exercise the fix only on 3.11 (on 3.13 `resolve` does not raise); `make py311` must pass.
- make check green (2559 passed); make live and `pytest -m macos_live` 1471 passed. Next: T-12.2–T-12.4.
## 2026-12-17T23:21:19+01:00 T-12.2 Fact check of the 38 new curated cards — DONE
- 19 of 38 cards corrected against their man page or allowed help text; one row per card and the kept unconfirmed claims in `reviews/content-0.1.0.md`.
- 7 `danger` lines added by hand (ctags 2, docker-compose down, gem/npm/pip3 uninstall, patch -R); docker prune and kubectl delete dangers reworded.
- leaks-stacks now uses `MallocStackLogging=YES` (`-atExit` already sets `lite`, leaks(1)).
- Warning: clang(1) on this Mac names gnu++98 as the C++ default; the clang++/g++ notes quote the manual. The compiler itself may default to a newer standard; recheck if the Command Line Tools page changes.
- No YAML intents changed. Verify stats: exec 62.5%, static 37.5%, skip 0%. Gold set 0.96 (48 of 50); make live 1471 passed; make check 2549 passed.

## 2026-12-18T03:14:44+01:00 T-12.3 End-to-end test of the app on the real index — DONE
- `tests/live/test_journeys_live.py`: 74 live tests, journeys 1-31 of the brief (TUI under Pilot over the session index or a private copy, CLI forms in a subprocess); entries picked by kind from the index, no skip on this Mac. Report `reviews/usability-0.1.0.md` (section Journeys only; T-12.4 adds Screens and Usability).
- Three defects fixed, each with a fast test over the fixture index (D-085): F-1 `j`/`k` dead in the card lists (shared `MOVE_KEYS` in `tui/widgets/_keys.py`), F-2 Help said `?` hides the help, F-3 a stack trace on stderr with an unwritable data folder (`log_to_file` installs a `NullHandler`). Help snapshots updated, text only.
- Reviewer: tightened the unit test of the `NullHandler` (exactly one added). The executor's scratch `tests/live/test_probe_tmp.py` (docstring only) was left untracked, not committed: delete it.
- Warning for T-12.4: the live suite now takes about 4 minutes (two real builds more in the journeys).
- make check green (2565 passed); make live and `pytest -m macos_live` 1545 passed.

## 2026-12-18T04:13:13+01:00 T-12.4 Visual and usability check of every screen — DONE
- Report `reviews/usability-0.1.0.md`: sections Screens (219 frames, 43 states x 5 sizes plus guard sizes; table + F-4..F-14) and Usability (five tasks, key counts, ideas ordered by importance). Not every frame was read as an image: the rest by painted text and automated checks over all SVGs (palette, bold, borders); the report says which.
- Four defects fixed with failing-first tests over the fixture index (D-086): F-4 `↑↓`/`Enter` on the home now act on Recent and leave the footer when there is no list; F-5 `1-5 tabs` and `m manual` leave the footer when they do nothing (`m` is its own action `show_manual`); F-6 five tabs at 60-63 cols cut a label (`CardView.-tight`); F-7 IngestScreen progress line wrapped at 60 cols (now cut with `…`). Four snapshots changed, footer text only.
- Open for T-12.R / a later task: F-10 `manparse.extract_builtins` indexes prose words of zshbuiltins(1)/bash(1) as builtins (`to`, `of`, `All`, `accepting`, ...): outside `tui`, a real defect of the index, list it in `final.md`. F-8/F-9 (no card body at 60x12), F-11..F-14 and the light-terminal contrast are taste, for the user.
- README screenshots are out of date since D-082: T-12.5.
- The executor's emptied scratch files `tests/live/test_shots_{analyze,builtin,keys,scratch}.py` and `tests/tui/test_scratch_cjk.py` (docstring only) are untracked and not committed; the reviewer could not delete them (rm denied): delete them. `.cache/shots/` holds the frames (gitignored).
- make check green (2573 passed); make live and `uv run pytest -m macos_live` 1545 passed.

## 2026-12-18T04:29:13+01:00 T-12.5 Release documents and installation from a clean clone — DONE
- New `CHANGELOG.md` (Keep a Changelog 1.1.0, `[0.1.0] - not released yet`) and `docs/release-notes-0.1.0.md` (draft, for users); README Status updated (3438 entries, 55 MB, date, known limits).
- Numbers measured in this task: verify stats 1436 examples, exec 62.5%, static 37.5%, skip 0; `--rebuild` 3438 entries in 8.6 s idle and 12.0 s under `make check`; index 55M; gold set 0.96 (48 of 50, same two misses). The 27 of 30 control set is quoted from D-077, not re-measured.
- Reviewer fixed the release notes: a change of `config.toml` does not rebuild by itself (it is `SYSTEM_CHANGED`: only the home hint `system changed: press r twice to rebuild`); added F-9 (60x12 boxes lose their bottom border).
- Clean-clone install passed with temporary `UV_TOOL_DIR`/`UV_TOOL_BIN_DIR`/`LEVA_HOME` (`--offline` sufficed); the user's `uv tool list` was the same before and after. `git pull` was not run (not allowed in the loop; the clone had nothing new).
- README screenshots (05063d7) already show the D-082 screen; kept. CONTENT-GUIDE unchanged (no fact changed in Phase 12).
- For T-13.x: the curated counts live in README, CHANGELOG and the release notes (three places).
- make check green (2573 passed); `tests/unit/test_readme.py` 8 passed.

## 2026-12-18T05:49:27+01:00 T-12.R Release gate — DONE
- `final.md` has `## Release gate 0.1.0 (2026-12-18)`: steps table, PRD §7 table, coverage line, open list, `Verdict: 0.1.0 can be released: yes` (source-only, D-081) after the user runs step 7 (design-system diff; reading the external file is denied in the loop). `phase-12.md` has the T-12.R section (RC 1-10, R-1..R-5).
- R-1 fixed T-12.4 F-10: `manparse.extract_builtins` drops wrapped prose and synopsis continuation lines and keeps only names shaped `[a-z][a-z0-9_-]*` or `. : [ -`; live index 178 -> 157 builtin rows, the 21 removed are all non-commands, no real builtin lost (reviewer checked a forced rebuild). Six new unit tests, failing first.
- Step 5 (`--rebuild`, `doctor`) measured through `tests/live/test_cli_live.py` (temp `HOME`: 3412 entries, 234 curated, no `bun`/`uv`); real home 3417 entries, 236 curated. README says "about 3400", the release notes quote both.
- Warning: the index fingerprint does not include the code, so an index built before R-1 (the user's install of 2026-12-15) keeps the prose builtins until `leva --rebuild` or `r` twice; `make verify` also reuses a fresh `.cache/leva/index.db` (use `uv run python -m tools.build_index --out .cache/leva/index.db --force`).
- Reviewer reran: make check 2586 passed, coverage gate passed; `uv run pytest -m macos_live -q` and `make live` 1545 passed each; `make py311` 2586 passed; gold set 0.96 (same two misses).

## 2026-12-18T15:27:25+01:00 release 0.1.0 — DONE
- Interactive session. The user approved the release: tag v0.1.0 and a GitHub release from docs/release-notes-0.1.0.md. README, CHANGELOG and notes no longer say "not released". No PyPI, no Homebrew (D-081).
- Open: Phase 13 (git cards), T-8.11, the [USER] tasks.
