# Leva

*Less effort, more thought.*

Leva is a terminal encyclopedia of shell commands for macOS. Type a command, or
what you want to do, and get a clear explanation with examples ready to copy.

![Searching for "compress a folder": the results on the left, the card of tar on the right](docs/images/search.png)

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

**Explains and copies.** Every command has a card with five tabs: overview,
examples, subcommands, related commands and the full manual. Pick an example,
press `c` and paste it in your shell. Leva never runs anything itself.

![The examples of tar, with the second one just copied to the clipboard](docs/images/examples.png)

**Warns before it hurts.** Examples that delete or overwrite say exactly what
you would lose, on screen and again when you copy them.

![The examples of rm, each with a warning about what it deletes](docs/images/danger.png)

**Knows your Mac.** The index is built from the programs, man pages and shell
builtins installed on this machine. Curated cards add notes on where macOS
differs from GNU/Linux.

**Stays on your Mac.** Leva makes no network connections.

## Where the content comes from

| Source | What it gives |
|---|---|
| Your Mac | every executable, man page and zsh/bash builtin |
| Curated cards | explanation, search intents, macOS notes and examples, written for Leva |
| [tldr-pages](https://tldr.sh) | a snapshot with more examples for thousands of commands |

Curated examples are tested: most run in a sandbox and have their output checked;
those that cannot run safely there are checked against the manual instead.

```mermaid
flowchart LR
    mac["Programs, man pages,<br>shell builtins"] --> index[("Local index<br>SQLite + FTS5")]
    curated["Curated cards"] --> index
    tldr["tldr-pages snapshot"] --> index
    index --> search["Search"] --> card["Card"] --> clip["Clipboard"]
```

## Try it

Requires macOS, Python 3.11+ and [uv](https://docs.astral.sh/uv/).

```
git clone <this repo> && cd leva-sh
uv sync
uv run leva
```

The first launch builds the index, which takes about ten seconds and 60 MB of
disk. To try it without touching your real data directory, use an isolated one:

```
LEVA_HOME=$(mktemp -d) uv run leva
```

A packaged install (`pipx install leva` or a Homebrew tap) is planned, not
available yet.

## Usage

```
leva                 open the search
leva <words>         open the card of that command, or search for the words
leva --rebuild       rebuild the index without the TUI
leva --version       show the leva and content versions
leva --about         show version, index facts, licences and attribution
leva doctor          check the installation (--offline: skip man pages and index)
```

Inside the TUI:

| Key | Action |
|---|---|
| `/` | search |
| `↑` `↓`, `j` `k` | move |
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
| `q`, `Ctrl+C` | quit |

## Status

In development, usable from source. The TUI, the CLI and `leva doctor` work;
curated content and the final polish are still in progress.
Last updated 2026-12-10: 70 of 97 planned tasks done.

| Phase | Scope | State |
|---|---|---|
| 0 | Foundations, conventions, spikes | done |
| 1 | Domain types, placeholders, paths, clipboard, config | done |
| 2 | System sources, man page parsing, subcommands | done |
| 3 | Curated content: schema, validation, loaders | done |
| 4 | Index storage (SQLite + FTS5) and repository | done |
| 5 | Search and library | done |
| 6 | Ingest (building the index from this Mac) | done |
| 7 | Example verification and first curated commands | done |
| 8 | TUI | done, except the new visual conventions |
| 9 | CLI and `doctor` | done |
| 10 | Curated content expansion | in progress (86 of 150+ commands curated) |
| 11 | Performance, robustness, polish | planned |

Recipes are planned for v1.x and tutorials for v2.

## Development

| Command | What it does |
|---|---|
| `make check` | lock check, ruff, format check, mypy strict, import contracts, tests with coverage, coverage gate |
| `make test` | tests (without the live macOS suite) |
| `make live` | tests against this Mac's real man pages and executables |
| `make verify CMD=<name>` | rebuild the index, then verify the curated examples of one command in a sandbox |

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
