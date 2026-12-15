# Content guide

How to write and verify the curated commands of Leva. Curated content is what makes a command
card useful: a plain-language summary, an explanation, search intents, notes about macOS and
examples that have been checked. The strict rules live in `DECISIONS.md` D-045 (schema),
D-016 (verification safety), D-030 (danger) and D-059/D-060 (verifier); this guide is the
working summary.

## File layout

One file per command: `src/leva/content/commands/<name>.yaml`.

```yaml
schema: 1
kind: command
name: ls                  # equal to the file stem
section: "1"              # quoted string, optional
summary: One line, at most 120 characters.
explain: >-
  Two to six sentences in your own words.
intents:                  # 3-8 things a person types when they need this command
  - list files in a folder
tags: [files]
notes:
  - kind: macos           # bsd-gnu | zsh-bash | macos | safety
    text: >-
      A claim you checked against the macOS man page.
examples:
  - id: ls-hidden         # <name>-<slug>; the slug never starts with `tldr-`
    desc: Include names that start with a dot
    cmd: ls -A {{directory}}
    danger: why this is destructive   # only for destructive examples (see below)
    verify:
      mode: exec
related: [find, stat]     # 2-6 commands
subcommands: []           # curated subcommands, optional
help_probe:               # optional, see "Help probes"
  args: [help]
  profile: two-col
```

The schema is strict: an unknown key is an error, `section` and `min_macos` must be quoted
strings, `null` is never accepted, and a multi-line `cmd` needs a backslash before every
newline. `make verify` reports the first problem as `commands/<name>.yaml:<path>: <reason>`.

### Commands that share a manual page

A curated file attaches to the entry whose name equals its `name` exactly; aliases are not
looked up (D-055). `pbpaste` has no page of its own (`pbcopy(1)` documents both), so it is an
alias of `pbcopy` and a `pbpaste.yaml` would never reach the index: build output says
`skipped pbpaste: curated command not installed`. Put the examples of such a twin in the file
of the entry that holds the page (`pbcopy.yaml`, ids `pbcopy-...`) and mention the twin in
`summary` and `explain`. `tests/live/test_ingest_live.py` fails when a curated file has no
entry of its own name.

## The batch procedure

For each command:

1. Read the local man page: `mandoc -T ascii <path> | col -bx`.
2. Write the YAML in your own words (see Licensing).
   - summary at most 120 characters; explain 2-6 sentences; 3-8 intents;
   - notes only for claims you checked against the macOS page;
   - 3-8 examples, each with a `verify` block; 2-6 related commands.
3. Run `make verify CMD=<name>`. Everything must pass.
4. After a batch run `uv run python -m leva.verify --index .cache/leva/index.db --stats`
   and record the cumulative ratios. The targets are exec at least 60% and skip under 15%.

`make verify` builds the index into `.cache/leva/index.db` first (about 8 s) and says
`index fresh: <path>` when nothing changed, then verifies the command. Editing any curated
YAML counts as a content change, so the next run rebuilds. Probe failures during the build
print as `warning: ...` lines; they are not errors of your YAML.

## Notes and names

- Note kinds: `macos` is for behaviour described on the macOS page that can surprise a reader, also
  when other systems share it; `bsd-gnu` names a difference from the GNU tool; `zsh-bash` a
  difference between the shells or from their builtin; `safety` a way to lose data or be misled.
- When one program has two names (`less` and `more`), look in the page for what changes under the
  second name: an option can mean something else.
- Quote `'true'`, `'false'`, `'yes'` and `'no'` in `name`, `related` and `bind`: YAML reads them
  as booleans.

## Choosing a verify mode

| Mode | Use it for | What it checks |
|---|---|---|
| `exec` | Everything that is safe and repeatable. Prefer it. | Runs the command in the sandbox and checks the result. |
| `static` | Commands on the exec denylist and nondeterministic output. | The program exists and every flag appears in the documentation. |
| `skip` | Destructive or privileged examples only. | Nothing; `reason` is required. |

### exec

`setup` and `cmd` are two separate `zsh -f -c` scripts. Both start in the sandbox home.

- HOME and the working directory are `<root>/home`. `TMPDIR` is `<root>/tmp`, outside HOME,
  so `ls` output stays clean.
- `PATH` is exactly `/usr/bin:/bin:/usr/sbin:/sbin`: Homebrew tools are not available.
- No network, no writes outside the sandbox, no signals to other processes.
- Each example gets a fresh directory named after its id, so examples never see each other.
- `{{name}}` placeholders in `cmd` are replaced literally from `bind` (no quoting: `a b` is
  two words). `bind` must hold exactly the placeholders of `cmd`.
- Create fixtures in `setup`: `setup: mkdir d && touch d/a d/b`.
- Checks, first failure wins: `expect_exit` (default 0), each string of `stdout_contains`,
  `stdout_regex` (searched with multiline mode, so `^` and `$` match at line breaks) and
  `files_exist` (paths relative to HOME). There is no "file is absent" check: print the
  directory and match it with `stdout_regex`.
- `min_macos: "14"` skips the example on older systems (`needs macOS 14`).

Write checks that can fail:

- `^$` matches the end of any output. For "prints nothing" use `\A\Z`.
- `\s` also matches a newline. For columns and spacing use `[ \t]+`.
- `^...$` can match any line. To check the whole output, anchor it with `\A` and `\Z`.
- Match what the option does, not the text of a `bind` value that the command only repeats.

The exec denylist (D-016) is rejected by validation in `cmd` and `setup`: `sudo su doas
shutdown reboot halt diskutil hdiutil launchctl defaults pmset networksetup scutil
softwareupdate tmutil systemsetup kill killall pkill crontab ssh ssh-add ssh-agent scp sftp
curl ping traceroute dig nslookup host nc open osascript say screencapture pbcopy pbpaste
security xcode-select mdutil mdfind spctl dscl passwd login brew`. Use `static` for those.

### static

The command text is split into simple commands without running anything (D-045 describes how:
placeholders count as their names, `;` `&&` `||` `|` `&` separate commands, wrappers such as
`sudo`, `xargs` and `env` and every `find -exec` clause are looked into). Then:

- each program must be an entry of the index or an executable in `/usr/bin`, `/bin`,
  `/usr/sbin` or `/sbin`;
- each flag must appear in the man or help text of that program. A short cluster is split
  into single flags (`-lhS` is `-l -h -S`), a long flag is compared before `=`, a pure number
  such as `-5` always passes and everything after `--` is an operand;
- for `git commit -m x` the text of the `git-commit` page counts too.

Limitations, so you can work around them:

- attached values fail (`-F,`, `-n5`, `-I{}`): write `-F ','` and `-n 5`;
- commands inside quotes (`sh -c '...'`), shell keywords (`for`, `if`) and functions are not
  seen as commands; `for` is reported as an unknown program;
- a program that is only on the PATH has no text, so any flag on it fails with
  `no documentation for <program>`.

### skip

Only for destructive or privileged examples that cannot run even in the sandbox. Always give
a `reason`. Use skip rarely: the cumulative target is under 15%.

## Danger warnings

An example that matches a destructive pattern needs a specific `danger` reason on one line,
for example `deletes permanently, no Trash, no undo`; validation fails otherwise (D-030). The
patterns (D-045): `rm`, `unlink`; `dd` with `of=`; `find -delete`; `rsync --del*`; `git reset
--hard`, `clean -f`, `push -f` or a `+refspec`, `branch -D`, `stash drop|clear`; `diskutil`
erase and format verbs; `newfs*`; `defaults delete`; `crontab -r`; `tmutil delete*`;
`security delete-*`; `dscl -delete`.

The detector is lexical and has known gaps: overwriting with `mv`, `cp` or `>`, `shred`,
`truncate`, `git checkout .`, `git restore` and `sh -c '...'` are not detected, and a dry run
such as `git clean -fn` is reported. Add `danger` by hand wherever an example can lose data,
also when it only creates: `tar -czf` and `gzip -c ... > file` replace an archive or file that
already has the name. A destructive example may still be `exec` when it only touches its own `setup` fixtures; the
sandbox denies writes anywhere else.

## Help probes

For a command whose subcommands are not in its man page, `help_probe` names a read-only
invocation whose output Leva parses at build time (D-009, D-044):

| Profile | Output it parses |
|---|---|
| `two-col` | Indented `name   description` lines. |
| `git-list` | Headings at column 0 with indented names below; the `Command aliases` block is skipped. |
| `brew-commands` | A plain list of names, one per line, without descriptions. |

`args` never contains whitespace. Only commands with a `help_probe` are ever run by the build.

## Commands

| Command | What it does |
|---|---|
| `make verify CMD=<name>` | Build the index if stale, then verify every example of one command. |
| `uv run python -m leva.verify --index .cache/leva/index.db --stats` | Count the modes of all curated examples (`--index` is required, but the file is not read). |
| `uv run python -m leva.verify --index .cache/leva/index.db --source tldr` | Static check of the vendored tldr examples; a report, it can fail. |
| `make live` | The live suite: every curated example must pass, the tldr static report is logged. |
| `make check` | The full gate. |

Output is one line per example, `pass|fail|skip <id>: <detail>`, then a summary. The exit
status is 0, 1 when an example failed and 2 for an error such as an unknown command, invalid
YAML or a missing index. `--min-macos V` pretends the current macOS is `V`.

## Licensing

Curated content is CC BY 4.0 (`LICENSE-CONTENT`), code is MIT. Write original text. Never copy
or closely paraphrase man page, help output or tldr prose into a YAML file or a fixture; use
them to understand the command, then say it your own way. tldr data enters the repository only
through `tools/vendor_tldr.py` (D-017).
