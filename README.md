# Leva

*Less effort, more thought.*

Leva is a terminal TUI for macOS that works as an encyclopedia of shell
commands. It combines curated, searchable command references with examples
and a local index of the man pages already installed on your machine.
Recipes are planned for v1.x and tutorials for v2. Built with Python and
Textual; the CLI command is `leva`.

Leva is a vibecoded app: it is built with AI assistance, with the aim of
sparing us needless effort, like digging through man pages or searching the
web for the right flags, so attention goes to the work that matters.

## Status

In development, usable from source. The TUI, the CLI and `leva doctor` work;
curated content and the final polish are still in progress.
Last updated 2026-12-09: 66 of 97 planned tasks done.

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
| 8 | TUI | done, except the new visual conventions and the phase review |
| 9 | CLI and `doctor` | done |
| 10 | Curated content expansion | in progress (58 of 150+ commands curated) |
| 11 | Performance, robustness, polish | planned |

## What it does

- Indexes every executable, man page and shell builtin on this Mac into a
  local SQLite + FTS5 index (no network).
- Searches by command name or by what you want to do ("extract tar archive").
- Shows a card per command: overview, examples, subcommands, related
  commands and the full man page.
- Curated commands add a plain-language explanation, notes on macOS vs GNU
  differences and examples verified in a sandbox; a vendored snapshot of
  tldr-pages adds more examples.
- Copies an example to the clipboard with one key.

## Usage

```
leva                 open the search
leva <words>         open the card of that command, or search for the words
leva --rebuild       rebuild the index without the TUI
leva --version       show the leva and content versions
leva --about         show version, index facts, licences and attribution
leva doctor          check the installation (--offline: skip man pages and index)
```

The first launch builds the index. Inside the TUI:

| Key | Action |
|---|---|
| `/` | search |
| `↑` `↓`, `j` `k` | move |
| `Enter` | open the highlighted result or copy the highlighted example |
| `1`–`5` | card tabs: Overview, Examples, Subcommands, Related, Manual |
| `←` `→`, `h` `l` | previous / next tab |
| `c` | copy the selected example |
| `m` | open the Manual tab |
| `[` `]` | previous / next man page section |
| `Backspace`, `Alt+←` / `Alt+→` | back / forward in the card history |
| `r` twice | rebuild the index |
| `a` | about |
| `?` | help |
| `Esc` | back / close |
| `q`, `Ctrl+C` | quit |

## Run from source

Requires macOS, Python 3.11+ and [uv](https://docs.astral.sh/uv/).

```
git clone <this repo> && cd leva-sh
uv sync
uv run leva
```

To try it without touching your real data directory, use an isolated one:

```
LEVA_HOME=$(mktemp -d) uv run leva
```

A packaged install (`pipx install leva` or a Homebrew tap) is planned, not
available yet.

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
