# Leva

*Less effort, more thought.*

Leva is a terminal encyclopedia of shell commands for macOS. Type a command, or
what you want to do, and get a clear explanation with examples ready to copy.

![Searching for "compress a folder": the results on the left, a preview of tar on the right](docs/images/search.png)

## Why

You know what you want to do, but not the flags. The man page has the answer
buried among every other option, and web results are often written for Linux,
where the same command can behave differently. Leva puts the answer in your
terminal: what the command does, how it differs on macOS, and a command to paste.

Leva is a vibecoded app: it is built with AI assistance, with the aim of
sparing us needless effort, like digging through man pages or searching the
web for the right flags, so attention goes to the work that matters.

## What it does

**Finds commands by intent.** Search `tar`, or search `compress a folder`. When
a result matched what you meant rather than its name, `via:` says why.

**Explains and copies.** Every command has a card with up to five tabs: overview,
examples, subcommands, related commands and the full manual. Pick an example,
press `c` and paste it in your shell. Leva never runs an example.

![The examples of tar, with the second one just copied to the clipboard](docs/images/examples.png)

**Warns before it hurts.** Examples that delete or overwrite say exactly what
you would lose, on screen and again when you copy them.

![The examples of rm, each with a warning about what it deletes](docs/images/danger.png)

**Knows your Mac.** The index is built from the programs, man pages and shell
builtins installed on this machine. Curated cards add notes on where macOS
differs from GNU/Linux.

**Stays on your Mac.** Leva makes no network connections. To build the index it runs
only `mandoc`, `manpath`, `sw_vers` and the command lists of `brew`, `launchctl`,
`docker`, `docker-compose`, `kubectl` and `uv`; to copy, `pbcopy`.

## Where the content comes from

| Source | What it gives |
|---|---|
| Your Mac | every executable, man page and zsh/bash builtin |
| Curated cards | explanation, search intents, macOS notes and examples, written for Leva |
| [tldr-pages](https://tldr.sh) | a snapshot with more examples for thousands of commands |

Curated examples are tested: most run in a sandbox and have their output checked;
those that cannot run there are checked against the manual instead. A tool without a
manual, such as npm or docker, is only checked to exist.

```mermaid
flowchart LR
    mac["Programs, man pages,<br>shell builtins"] --> index[("Local index<br>SQLite + FTS5")]
    curated["Curated cards"] --> index
    tldr["tldr-pages snapshot"] --> index
    index --> search["Search"] --> card["Card"] --> clip["Clipboard"]
```

## Install

Requires macOS 13 or later (developed and tested on macOS 27, Apple Silicon) and
[uv](https://docs.astral.sh/uv/), which brings Python 3.11+ if
you do not have it.

```
git clone https://github.com/progrisriport/leva-sh.git
uv tool install ./leva-sh
leva
```

The first launch builds the index, which takes about ten seconds and 55 MB of
disk; after that Leva starts in about a quarter of a second. If something looks
wrong, run `leva doctor`.

| | |
|---|---|
| Update | `git pull` in the clone, then `uv tool install --reinstall ./leva-sh` |
| Uninstall | `uv tool uninstall leva`, then delete the two folders below |
| Index | `~/Library/Application Support/leva/` |
| Log | `~/Library/Logs/leva/` |

To try it without installing anything or touching those folders:

```
cd leva-sh && LEVA_HOME=$(mktemp -d) uv run leva
```

There is no package on PyPI or Homebrew yet.

## Usage

```
leva                 open the search
leva <words>         open the card of that command, or search for the words
leva --rebuild       rebuild the index without the TUI
leva --version       show the leva and content versions
leva --about         show version, index facts, licences and attribution
leva --help          show the options
leva doctor          check the installation (--offline: skip man pages and index)
```

Inside the TUI:

| Key | Action |
|---|---|
| `/` | search |
| `↑` `↓`, `j` `k` | move; in the Manual tab: scroll |
| `PgUp` `PgDn` | page up / down, also in the overview and the manual |
| `g` `G`, `Home` `End` | first / last line or result |
| `Shift+←` `Shift+→` | in the Manual tab: scroll sideways |
| `Enter` | open the highlighted result or copy the highlighted example |
| `1`–`5` | card tabs: Overview, Examples, Subcommands, Related, Manual |
| `←` `→`, `h` `l` | previous / next tab |
| `c` | copy the selected example |
| `m` | open the Manual tab |
| `[` `]` | in the Manual tab: previous / next man page section |
| `Backspace`, `Alt+←` / `Alt+→` | back / forward in the card history |
| `r` twice | rebuild the index |
| `a` | about |
| `?` | help |
| `Esc` | back / close |
| `q`, `Ctrl+C` | quit (`q` only outside the search box) |

The mouse works too: click a result, a tab, an example (it is copied) or a related
command, and scroll with the wheel.

### Configuration

Optional, in `~/Library/Application Support/leva/config.toml`:

```toml
sections = ["1", "8"]                  # man sections to index
extra_bin_dirs = ["~/bin"]             # more folders of commands
extra_man_paths = ["~/share/man"]      # more folders of man pages
```

Run `leva --rebuild` after a change.

## Status

Version 0.1.0, not released yet: complete and usable from source.
Last updated 2026-12-18.

- 236 curated commands with 1436 examples, all verified: 63% by running them in a
  sandbox, the rest against the manual, or only by name when the tool has none.
- About 3400 commands indexed on the development Mac (macOS 27): 3417 with the home folder
  of the developer, 3412 with an empty one.
- 50 "I forgot the command" queries: the right one is in the first three results
  48 times. Five cards were tuned on queries that had failed; on 30 other queries,
  not used for tuning, it was 27 times.

Known limits: the placeholders of an example are not highlighted; the interface
and the content are in English only; only Apple Silicon with macOS 27 has been tried;
the search can miss a command named inside a long question (`chmod` works, `what does
chmod do` does not). More in `CHANGELOG.md`.

Recipes are planned for v1.x and tutorials for v2.

## Development

| Command | What it does |
|---|---|
| `make check` | lock check, ruff, format check, mypy strict, import contracts, tests with coverage, coverage gate |
| `make test` | tests (without the live macOS suite) |
| `make py311` | tests on Python 3.11 |
| `make live` | tests against this Mac's real man pages and executables |
| `make verify CMD=<name>` | rebuild the index, then verify the curated examples of one command in a sandbox |
| `uv run python -m tools.bench_startup` | measure the startup time |

Curated commands live in `src/leva/content/commands/<name>.yaml`; see
`docs/CONTENT-GUIDE.md` for how to write one. Design documents are in
`docs/design/leva-sh/`.

## License

Leva is dual-licensed:

- Source code: MIT License (see `LICENSE`).
- Curated content (YAML data under `src/leva/content/`): Creative Commons
  Attribution 4.0 International, CC BY 4.0 (see `LICENSE-CONTENT`).

Third-party attributions, including the tldr-pages snapshot, are listed in
`NOTICE.md`.
