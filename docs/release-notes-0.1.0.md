> **Draft.** Not published. The user decides if and when to turn it into a GitHub release.

# Leva 0.1.0

*Less effort, more thought.*

Leva is a terminal encyclopedia of shell commands for macOS. Type a command, or what you want to
do, and get a clear explanation with examples ready to copy. It is built from the programs, man
pages and shell builtins installed on your Mac, with curated cards that say where macOS differs
from GNU/Linux. Examples that delete or overwrite warn you before you copy them, and Leva never
runs an example.

## Requirements

- macOS 13 or later. Developed and tested only on macOS 27 with Apple Silicon; other versions and
  Intel Macs are untested.
- [uv](https://docs.astral.sh/uv/), which brings Python 3.11 or later if you do not have it.

## Install, update, uninstall

```
git clone https://github.com/progrisriport/leva-sh.git
uv tool install ./leva-sh
leva
```

| | |
|---|---|
| Update | `git pull` in the clone, then `uv tool install --reinstall ./leva-sh` |
| Uninstall | `uv tool uninstall leva`, then delete `~/Library/Application Support/leva/` and `~/Library/Logs/leva/` |

There is no package on PyPI or Homebrew yet. If something looks wrong, run `leva doctor`.

## First launch

The first launch builds the index of the commands of this Mac. It took 9.4 s to 12.0 s on the
development Mac (3412 to 3417 entries) and the index takes 55 MB of disk. It is rebuilt with
`leva --rebuild` or by pressing `r` twice; do one of them after a change of `config.toml`. When
the programs or man pages of the Mac change, the home screen says `system changed: press r twice
to rebuild`. Later launches start in about a quarter of a second.

## Privacy

Leva makes no network connections. To build the index it runs only `mandoc`, `manpath`,
`sw_vers` and the command lists of `brew`, `launchctl`, `docker`, `docker-compose`, `kubectl`
and `uv`; to copy, `pbcopy`. Nothing leaves your Mac.

## Numbers

Measured on the development Mac (macOS 27.3, Apple Silicon) on 2026-12-18.

- 3417 commands indexed, of which 236 have a curated card with 1436 examples (3412 and 234 when
  the home folder has no `bun` and no `uv`: a card exists only for an installed command).
- Every curated example is verified: 62.5% (898) by running it in a sandbox, 37.5% (538) against
  the manual, or only by name when the tool has no manual (docker, npm). No example is skipped.
- 50 "I forgot the command" queries: the right command is among the first three results 48 times
  (96%). Five cards were tuned on queries that had failed, so this figure is biased; 30 other
  queries, not used for tuning, gave 27 of 30 (decision D-077).

## Known limits

- Placeholders of an example (`archive`, `folder`) are copied as written and not highlighted.
- Tried only on Apple Silicon with macOS 27; macOS 13 to 26, Intel Macs and other terminals are
  untested.
- The interface and the content are in English only.
- No package on PyPI or Homebrew: install from source.
- Search: a question that contains a command name can rank other commands first (`what does
  chmod do`); the name alone finds it. Two gold queries miss the top three: `which macos version
  do i have` (`sw_vers`) and `how long has the computer been on` (`uptime`).
- `local` has no card of its own.
- The cards of the Java tools (`java`, `javac`, `jar`, ...) need a JDK; macOS has no Java of its
  own. Their examples were run with one.
- Tools in your home folder are indexed only from `~/.local/bin`, `~/.bun/bin` and `~/.cargo/bin`;
  more folders go in `extra_bin_dirs` of `config.toml`.
- At the smallest size (60x12) the card has no room for its examples and some boxes lose their
  bottom border; use a larger window.
- The colours are made for dark terminals; on a white background the text and the accent are hard
  to read.
- A few facts of the curated cards come from common knowledge and were not confirmed by a local
  manual or help text (for example the Homebrew formula names, `docker system prune` contents
  and the lifecycle of `mvn`); the list is in `docs/design/leva-sh/reviews/content-0.1.0.md`.
- Small points of the screens: a result name longer than 20 characters pushes its summary one
  column to the right; the preview of the highlighted result paints its first example in bold
  accent as if it were selected; the About screen shows the tldr attribution as plain Markdown
  text; `[ ]` stays in the footer of the Manual tab when the page fits the screen.
- Two small points of the code with no effect on this Mac: the summary taken from a tldr page is
  cut at `e.g.` when a capital follows (no installed command has such a page), and the test for a
  loose match compares two weights with `==`, which is only right while they differ.
- Leva has been installed on the development Mac only since 2026-12-15, so it has not had two
  weeks of daily use yet.

## Licences

- Source code: MIT (`LICENSE`).
- Curated content: Creative Commons Attribution 4.0, CC BY 4.0 (`LICENSE-CONTENT`).
- The snapshot of [tldr-pages](https://tldr.sh) (CC BY 4.0) and other attributions are in
  `NOTICE.md`.
