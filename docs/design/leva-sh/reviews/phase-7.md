# Phase 7 review

- Date: 2026-12-09 · Scope: T-7.1 .. T-7.7 · Reviewer: executor session (Sonnet), confirmed by the Opus reviewer (see the end)

## Scope

Code: `tools/build_index.py`, `src/leva/verify/{_sandbox,_exec,_static,__main__}.py` (read in full),
`_report.py`, `tools/vendor_tldr.py` and `leva.content._policy` (`own_arguments`; checked through their tests, the gates
and the live runs, not re-read line by line). Data and docs: the 33 curated YAML files (now 32), `docs/CONTENT-GUIDE.md`,
DECISIONS D-057..D-060, the tldr snapshot as used by `test_tldr_static_report`. Checked against PLAN §4 RC, DITS §16,
ADR-0004, D-016, D-030, D-045, D-055, D-059, D-060 and the Phase 7 numbers of PRD §7.

## Checked items

Baseline before changes (HEAD `c33438b`): `make check` green, 2067 passed, 260 deselected, `content` 100.0%, `verify` 99.6%,
overall 99.9%. `make live` (as `uv run pytest -m macos_live`): 260 passed per the T-7.7 entry; this session's own baseline
run was not possible before the first fix, see the final numbers.

1. Public API matches DITS + DECISIONS: ok. `Verifier(repo, *, workdir, timeout, sandbox_exec, allow_unsandboxed, macos,
   clock)`, `StaticChecker`, `VerifyResult`, `curated_jobs`, `tldr_jobs` and the CLI match D-059/D-060.
2. Docstrings: ok. Every module states one responsibility; public items carry Args/Returns/Raises and the DITS §16 pre/post
   (`verify`: skip and `min_macos` run nothing, missing sandbox fails closed). Private helpers of `_static` have no
   docstring; they are one-liners and C901 passes.
3. Only `LevaError` crosses the boundary: ok. `prepare` and `run_script` wrap `OSError` as `VerificationError ... from exc`;
   a failed check is a `_CheckFailedError` caught inside `Verifier`; `main` turns `LevaError` into `error:`/`hint:`, exit 2.
4. No global mutable state, env/clock injected: ok. `clock`, `macos`, `workdir` are arguments, the sandbox env is built from
   constants (nothing inherited), `os.environ` appears only in `tools/build_index.py` (not `src`, and passed in).
5. Small functions, naming: ok (ruff C901 passes). `_check_options`/`_flags`/`_doc` are short; one tokenizer in `leva.content`.
6. Tests meaningful and deterministic: ok. TEST-STRATEGY verify row covered by `test_verify_exec.py`: isolated HOME, minimal
   env, timeout kills the group, missing `bind` fails, `skip` skips, a write outside the sandbox is denied and does not
   touch the real HOME; no sleeps. Live: every curated example runs in `test_curated_examples`. One gap, see F-3.
7. Coverage: ok. `content` 100.0% (gate 90), `verify` 99.6% (gate 85), overall 99.9%. The two uncovered lines are
   `store/_writer.py:213` and the `__main__` guard.
8. No `Any` in public APIs, no `cast`: ok in the files read.
9. Layers and arch: ok, `make check` runs `lint-imports` and the arch tests green; `verify` is imported by no runtime package.
10. Docs consistent: ok after F-1 and F-2 (CONTENT-GUIDE and D-061 updated).

Risk spots:

- **Sandbox.** The profile denies network, all file writes outside `<workdir>/<id>` (and `/dev/null`, `/dev/tty`,
  `/dev/fd`) and signals to other processes; the process group is killed on timeout. `sandbox-exec` is deprecated by Apple
  but works here (T-7.3 measured it); the checker fails closed when the binary is missing.
- **`stdout_regex` is a search in multiline mode** (documented in CONTENT-GUIDE). `^one\ntwo\n$` therefore also matches
  `zzz\none\ntwo\n`. Many curated examples use that shape. Kept: changing the semantics would ripple through every
  fixture; recorded in D-061 as a known limitation (F-3).
- **Static mode is lexical.** Flags are looked up in the man/help text of the entry, so a flag that appears in the text of
  another option passes. Acceptable for a check whose job is catching wrong flags in prose-written examples.

## Findings

- **F-1** (medium, content) `src/leva/content/commands/pbpaste.yaml` never reached the index. `pbpaste(1)` has no page of
  its own (`pbcopy(1)` documents both), so `pbpaste` is an alias of the `pbcopy` entry; D-055 attaches a curated file to
  the entry with exactly its name, so the build skipped it (`skipped pbpaste: curated command not installed`, "32 curated").
  The card would have shown nothing of the six `pbpaste` examples while `make verify CMD=pbpaste` and the live suite, which
  read the YAML, passed. Seen in the output of the first `make verify`.
- **F-2** (low, content) Missing `danger` on examples that replace or remove data without matching a D-045 pattern, found
  by scanning every example for overwrite/remove/stop shapes: `tar -czf` and `tar -acf` (replace the archive), `tar -xzf
  -C` (while the other two `tar -x` examples had it), `cp -R`, `cp -p`, `cp -v` (while `cp` and `cp -Rv` had it),
  `gzip -c ... > f` (while `cat ... > f` had it), `pbpaste > f`, `brew uninstall`, `launchctl bootout` and
  `launchctl kickstart -k`.
- **F-3** (low, test gap and limitation) Nothing checked that every curated file attaches to an entry (F-1 passed
  `make check` and `make live`); `stdout_regex` anchors are weaker than they look (see risk spots).
- **F-4** (low, content) `mv` explain said an existing destination is replaced "without asking"; the man page says mv
  prompts when the destination is not writable. `ps -ef` example said "owner" while `-f` shows the numeric uid (the name only
  with `-u`).
- **F-5** (low, content) `brew.yaml` `related` named `port` (MacPorts), which is no entry on macOS; enrichment drops it
  silently, so the card showed 3 related of 4 written. Found by checking every `related` name against the index (only this one).
- **F-6** (note, tldr data) 526 of the tldr static failures are the vendored alias pages, whose examples run `tldr`
  ("View documentation for the original command"). Noise in Leva. Not fixed: a filter is a converter change that needs
  `CONVERTER_REVISION` and a network run (out of scope, R8): follow-up for T-10.x, recorded in D-061.

## Fixes

- **F-1** `pbpaste.yaml` merged into `pbcopy.yaml` and removed: three examples (`pbcopy-paste-print`, `-save`, `-count-lines`;
  ids must start with `pbcopy-`, the first attempt failed validation), the `-Prefer`/image note, two intents, the summary and
  explain now cover the twin, `related` dropped the alias `pbpaste` and gained `wc`. 8 examples, all static (denylist).
  CONTENT-GUIDE has a section "Commands that share a manual page". D-061.
- **F-2** `danger` lines added to the ten examples above; `make verify CMD=tar|cp|gzip|brew|launchctl|pbcopy` pass. The
  CONTENT-GUIDE danger section notes that creating over an existing file also needs one.
- **F-3** New live test `test_every_curated_command_is_attached_to_an_entry` in `tests/live/test_ingest_live.py`: it failed on
  the unfixed tree (`['pbpaste']`) and passes after F-1. The regex limitation is documented, not changed (D-061).
- **F-4** `mv` explain gains "A destination you have no write permission for is the exception: mv asks before replacing
  it" (man page: "If the destination path does not have a mode which permits writing, mv prompts"); `ps-full-format` desc
  now says "user id".
- **F-5** `port` removed from the `brew` related list (3 left, within 2-6).
- **F-6** recorded only.

Amendments: D-061 (new). R10 edits: none.

## Content sample

Seed 7, command `random.Random(7).sample(sorted_ids, 10)` over the 238 example ids of all files in plain sorted order
(before F-1 changed the list):

`gzip-read`, `defaults-domains`, `launchctl-list`, `ps-memory`, `brew-list`, `cat-join`, `touch-create`, `mv-no-overwrite`,
`cd-home`, `kill-force`.

| id | Verified against | Verdict | Fix |
|---|---|---|---|
| `gzip-read` | `gzip.1`: `-d`, `-c`, zcat = `-c -d`, other formats readable, 32-bit size bug | ok; notes true; exec output proven by regex | none |
| `defaults-domains` | `defaults.1`: `domains`, domain/NSGlobalDomain/`-currentHost`, running-app warning | ok; static is right (denylist) | none |
| `launchctl-list` | `launchctl.1`: `list` (legacy, three columns), system domain readable by anyone, root to change | ok; static is right (denylist) | none |
| `ps-memory` | `ps.1`: `-a`, `-m` (sort by memory), `-c`, `-x`, `-o ... %mem`; `ps -aux` note and `-w`/`-ww` note | ok; static because the sandbox refuses setuid `ps` | `ps -ef` wording (F-4) |
| `brew-list` | `brew.1` (Homebrew's): `list` shows formulae and casks, `--formula`/`--cask`, `doctor` non-zero exit | ok; static is right (denylist) | `related` `port` (F-5) |
| `cat-join` | `cat.1`: files in order, `-` and no file read stdin, `-b -e -l -n -s -t -u -v`, no `-A`/`-T` | ok; exec regex proves the order | none |
| `touch-create` | `touch.1`: creates when missing, `-t`/`-d` forms, `-h` implies `-c`, no long options | ok; exec `files_exist` is enough | none |
| `mv-no-overwrite` | `mv.1`: `-n`, `-i`, `-f`, `-h`, `-v`, `-h/-n/-v` non-standard, no `-t` | ok; exec proves `a.txt` stays (a move would remove it) | explain, read-only exception (F-4) |
| `cd-home` | `zshbuiltins.1`: `cd` with no arg goes to `$HOME`, `-`, `old new`, `-L`/`-P`/`CHASE_LINKS` | ok; exec in the sandbox HOME | none |
| `kill-force` | `kill.1`: `-signal_number`, `9` KILL non-catchable, `-l [exit_status]`, super-user rule, `/bin/kill` takes pids | ok; `danger` present; static is right (denylist) | none |

Originality: each example and note was compared with the man page and with the tldr page of the same command in
`osx.jsonl`/`common.jsonl`; wording, examples and explanations differ (for instance tldr `mv -f` and `-t`-style examples, tldr
`ps aux` against our BSD `-ax`/`-o` set). Verify modes: every `static` of the sample is forced (denylist or sandbox
refusal); none could be `exec`; no `skip`.

CB limits over all 32 files, by script: summary <= 120, explain 2-6 sentences, 3-8 intents, 3-8 examples, 2-6 related,
every related name an entry or alias of the live index (except `port`, F-5): all within limits after the fixes.

## Phase 7 measurements

- `--stats` after the fixes: examples 235, exec 164 (69.8%), static 71 (30.2%), skip 0 (0.0%). Targets: exec >= 60%, skip < 15%,
  exec or static >= 85%: met.
- Live index of this Mac: 3431 entries (2782 man pages, 178 builtins), 32 curated, 999 subcommands, built in 8.8 s, 56.2 MB.
  Summary share 0.9626 (was 0.9608 in T-6.6; threshold 0.95). Subcommands: git 153, brew 110, diskutil 34, defaults 11,
  launchctl 45.
- tldr static report: 22 877 examples, 3 830 pass (16.7%) in 1.0 s. Breakdown by detail (scratch script over the same checker):
  17 977 `unknown program` (78.6%: uninstalled tools such as `jj`, `aws`, `az`, `cargo` and the 526 `tldr` alias examples),
  about 1 070 `undocumented flag` (docker 159, kubectl 135, npm 112, gh 104, git 73 and a long tail; sampled 25: GNU-only or
  tool-only flags, `lsd`, `jmap -dump`, `gcc -S`), a handful `no documentation for`. No checker bug seen; the low share
  is the uninstalled-programs share of tldr.

## Commands run

- `make check` at `c33438b` -> green, 2067 passed, 260 deselected (baseline).
- `make verify CMD=ls` -> 8/8; `--stats` -> 238 examples, exec 164, static 74, skip 0 (before the fixes).
- `uv run pytest -m macos_live tests/live/test_ingest_live.py -k curated_command_is_attached -q` -> 1 failed
  (`['pbpaste']`) before F-1's file removal.
- `make verify CMD=<pbcopy|mv|ps|brew|launchctl|tar|cp|gzip>` -> all pass after the fixes.
- `uv run pytest -m macos_live -q` -> 258 passed, 2067 deselected (260 - 6 `pbpaste` examples + 3 `pbcopy` examples + the
  new test).
- `uv run ruff format .` -> unchanged; `make check` -> green, 2067 passed, 258 deselected, coverage gate passed.

## Follow-ups carried forward

Items the Phase 7 entries left for this review that are not fixed here (no code change in a
content review; each needs its own task or a later phase):

- Section subcommand extraction ignores the second name of `name | name` headings and sections
  other than COMMANDS/SUBCOMMANDS/VERBS (launchctl LEGACY SUBCOMMANDS); launchctl works around
  it with a `help_probe`. For a later `subcmd` task.
- `git-list` would add guides and file formats (`attributes`, `hooks`, ...) if git ever gets a
  `help_probe`; it should stop at the guide/interface headings first.
- `related` names are checked only by hand (F-5 was found by a script); enrichment drops an
  unknown name silently. A live check is possible but depends on what this Mac has installed.
- Note kinds (`macos`, `bsd-gnu`, `zsh-bash`) are used loosely (less, unzip, awk); the guide
  does not define them strictly. For the T-10.x content batches.
- In-place edits (`sed -i ''`) are checked only by exit status: no check reads a file after
  `cmd`. Same limitation family as the multiline `stdout_regex` (D-061).

## Reviewer confirmation (Opus)

- Re-ran `make check` (2067 passed, 258 deselected, coverage gate passed), `make live`
  (258 passed), `--stats` (235 / exec 69.8% / static 30.2% / skip 0.0%) and reproduced the seed-7
  sample from the HEAD file list (238 ids, same 10). Checked the F-1 and F-4 claims against
  `pbcopy.1` (`-Prefer {txt | rtf | ps}`, text then EPS then RTF) and `mv.1` ("does not have a
  mode which permits writing ... prompts").
- Reviewer fix: the attach test now looks entries up with the file's `section`, so a curated file
  that targets one section of a multi-section name is checked against that section.
