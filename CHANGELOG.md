# Changelog

All notable changes to Leva are listed here.

The format follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/), and this project
follows [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [Unreleased]

Nothing yet.

## [0.1.0] - not released yet

The date is set when the release is published. Until then 0.1.0 is installed from source (see
`README.md`); there is no package on PyPI or Homebrew.

### Added

- Search by command name or by intent (`tar`, `compress a folder`). A result that matched what
  you meant rather than its name says why on a `via:` line; less likely results wait behind a
  `<n> more, less likely` row.
- A card for every command, with up to five tabs (Overview, Examples, Subcommands, Related,
  Manual); tabs with nothing to show are hidden. Subcommands such as `git commit` have a card of
  their own.
- Examples ready to copy: `c` or `Enter` copies the selected example to the clipboard, and Leva
  never runs one. Mouse and keyboard both work.
- Warnings on examples that delete or overwrite, saying what would be lost, on screen and again
  when the example is copied.
- A local index (SQLite and FTS5) built from the executables, man pages and zsh/bash builtins of
  this Mac, including the home-folder tools `~/.local/bin`, `~/.bun/bin` and `~/.cargo/bin`. It
  is built on the first launch (about nine to twelve seconds here) and rebuilt with `leva --rebuild`
  or by pressing `r` twice.
- 236 curated cards with 1436 examples, with notes on where macOS differs from GNU/Linux. Every
  example is verified: 62.5% by running it in a sandbox, the rest against the manual or by name.
- A snapshot of [tldr-pages](https://tldr.sh) (release v2.3) with more examples for thousands of
  commands; attribution in `NOTICE.md`.
- Command line: `leva`, `leva <words>`, `leva --rebuild`, `leva --version`, `leva --about`,
  `leva --help` and `leva doctor` (with `--offline`).
- Optional `config.toml` in `~/Library/Application Support/leva/` with the keys `sections`,
  `extra_bin_dirs` and `extra_man_paths`.
- A help screen (`?`), an about screen (`a`), card history (`Backspace`, `Alt+←`, `Alt+→`) and a
  guard screen for terminals smaller than 60x12.
- No network connection at any time; the programs the index build runs are listed in `README.md`.

### Known issues

- Placeholders of an example (`archive`, `folder`) are copied as written and not highlighted.
- Tried only on Apple Silicon with macOS 27. macOS 13 to 26, Intel Macs and the terminals other
  than the one of the development Mac are untested.
- The interface and the content are in English only.
- A question that contains a command name can rank other commands first (`what does chmod do`);
  the name alone (`chmod`) finds it.
- Two of the 50 queries of the gold set miss the top three: `which macos version do i have` and
  `how long has the computer been on`.
- Some words of the prose of the zsh and bash man pages are indexed as shell builtins (`to`, `of`,
  `All`).
- At the smallest size (60x12) the card has no room for its examples.
- The colours are made for dark terminals; on a white background the text and the accent are hard
  to read.
- `local` has no card of its own.
- The cards of the Java tools need a JDK, which macOS does not include.
