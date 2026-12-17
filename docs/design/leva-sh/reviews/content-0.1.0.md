# Content fact check 0.1.0 (T-12.2)

Date: 2026-12-17. Scope: the 38 curated cards added after T-FINAL (`git diff --name-status
c6c11b6..bbf150f -- src/leva/content/commands`). Reading only: no example was run outside
`leva.verify`.

"Checked against" means the local manual page (`mandoc -T ascii <page> | col -bx`) or, for
tools without a page, the help texts the loop allows (`<tool> --help`, `<tool> help <cmd>`).
Where no local text exists, the `exec` result of `make verify` is the only evidence and the
claim is listed under "Not verified".

Counts:

- Cards changed: 19 of 38 (the other 19 held up).
- Claims removed or reworded because the local text did not confirm or contradicted them: 15.
- `danger` lines added by hand where an example can lose data: 7 (ctags 2, docker-compose,
  gem, npm, patch, pip3); 2 existing ones reworded (docker prune, kubectl delete).
- Claims kept without local confirmation: listed in "Not verified" (20 groups).
- `make verify CMD=<name>` passes for all 19 changed cards. Cumulative stats after the
  change: 1436 examples, exec 898 (62.5%), static 538 (37.5%), skip 0 (0.0%); targets met
  (exec at least 60%, skip under 15%).

| card | checked against | changed |
|---|---|---|
| ar | ar(1), lipo(1), libtool(1) | nothing |
| bun | bun --help, bun add --help, bun install --help | explain: removed "starts faster" (no text confirms it), bunx "without installing it" reworded to "installs it first if needed" (help says "installing if needed"); notes: lock file name `bun.lock` removed, Homebrew source removed |
| bundle | bundle help, bundle help install/exec, bundle(1), gem help update (system gem dir `/Library/Ruby/Gems/2.6.0` confirms Ruby 2.6) | nothing |
| c++filt | c++filt(1) (llvm-cxxfilt) | nothing |
| clang++ | clang++(1) (clang page), xcode-select(1) | explain: "links the C++ library" reworded to "links them into a program"; note: "auto gives a warning" claim replaced by what the page says (default is gnu++98) |
| ctags | ctags(1) | added `danger` to ctags-files and ctags-folders: they replace an existing tags file |
| docker-compose | docker-compose --help (shows `docker compose`; `docker-compose help <cmd>` is not accepted) | added `danger` to docker-compose-down (removes the containers) |
| docker | docker --help, docker help run/exec/system prune | explain: added that `docker exec` takes -it, for a shell in a running container; docker-prune danger reworded to what the help says ("Remove unused data", asks once) instead of an exact list |
| g++ | clang++(1) (g++ has no page of its own, it runs clang++) | explain: removed "links the C++ library, which gcc alone does not do", added the a.out default; note: same gnu++98 correction as clang++ |
| gcc | clang(1) | gcc-debug desc: it only builds with the address checks, they report at run time |
| gcov | gcov(1) (llvm-cov gcov) | nothing |
| gem | gem help commands/environment/update/contents, bundle(1) | note: "a folder that the system owns" replaced by the real path `/Library/Ruby/Gems/2.6.0` shared by all users, and `--user-install` as the alternative; added `danger` to gem-uninstall |
| gh | gh --help, gh help pr/auth/repo | nothing |
| irb | irb(1) | nothing |
| jar | jar --help (Italian text), java_home(1) | nothing (`--keep-old-files` and `/usr/libexec/java_home -V` confirmed) |
| java | java --help, java_home(1) | note: removed "the newest one runs unless you set JAVA_HOME" (the page only says the preferred JVM is used); the advice to set JAVA_HOME stays |
| javac | javac --help | nothing |
| javadoc | no page, no allowed help; exec results of its three examples | nothing (see Not verified) |
| javap | no page, no allowed help; exec results of its five examples (class version 61 and 65 are Java 17 and 21) | nothing (see Not verified) |
| jdeps | no page, no allowed help; exec results of its four examples | nothing (see Not verified) |
| jshell | no page, no allowed help | nothing (see Not verified) |
| keytool | no page, no allowed help; exec results of its five examples | nothing (see Not verified) |
| kubectl | kubectl --help, kubectl help config/port-forward/delete | kubectl-delete danger: "stops the pod at once" replaced by "deletes the pod and ends its processes" (deletion is graceful by default) |
| leaks | leaks(1) | note: "valgrind does not support current Macs" removed (not in the page), replaced by what the page says about `-atExit` and MallocStackLogging; leaks-stacks now uses `MallocStackLogging=YES` because `-atExit` already sets the short history (`lite`); leaks-quiet desc: `-quiet` drops the header and the image list, it does not show "only the leaks" |
| mvn | mvn --help | nothing |
| node | node --help | node-check desc: "for errors" reworded to "the syntax" (help: "syntax check script without executing") |
| npm | npm --help, npm help install/ci/uninstall/run | added `danger` to npm-remove (deletes the package, edits package.json and the lock file); npm ci danger confirmed (the page says node_modules is removed) |
| npx | npx --help, npm help exec | safety note: "It asks before it downloads" narrowed, the page says `--yes` is assumed when stdin is not a terminal or in CI |
| patch | patch(1) | added `danger` to patch-undo (changes the files in place) |
| pip3 | pip3 --help, pip3 help install/uninstall | pip3-check `reason` said pip3 is not part of macOS, but pip3-list runs `exec` from /usr/bin: now says the result depends on the installed packages; added `danger` to pip3-uninstall |
| psql | psql --help (Italian text) | nothing |
| rake | no page, no allowed help; exec results of its four examples (`-T`, `-n`, default task) | nothing |
| sample | sample(1) | macos note: removed "other users' programs need administrator rights" and the Activity Monitor claim (not in the page), replaced by the page's rule on where the report goes (/tmp, also stdout) and the Instruments pointer |
| size | size(1) | nothing |
| sqlite3 | sqlite3(1) | nothing |
| strip | strip(1) | nothing |
| uv | uv --help, uv help python/tool, uv venv/run/python install --help | uv-tool desc: "for the whole Mac" reworded (it is a command for your user); macos note: removed "stay in your home folder" (the help names no default folder, only `--install-dir`) |
| vim | vim(1), vi(1) (same page as vim) | vim-view desc: `-R` does not remove the risk, `:w!` still saves; reworded to "so that you cannot save over it by mistake"; note: git editor wording widened ("for example with git config core.editor") |

## Not verified

Claims kept because they are common knowledge and harmless, but that no local text (page,
allowed help text) confirms. A reviewer who wants them gone can delete the sentence.

- bun: "Get it from bun.com" (the help prints that address, but not as a download page).
- bundle, gem, irb, rake: `brew install ruby` and PATH order for a newer Ruby.
- ctags: universal-ctags from Homebrew knows more languages; Ctrl-] and Ctrl-T in vim.
- docker, docker-compose: Docker Desktop provides the tool and the daemon must be running
  ("cannot connect to the daemon"); `docker compose up -d` runs in the background;
  `compose.yaml` is the file name; images made only for Intel are slower on Apple silicon;
  containers run Linux in a small virtual machine; the exact list of what `docker system
  prune` removes.
- g++: the GNU compiler from Homebrew has its version in the name (`g++-15`); `bits/stdc++.h`
  belongs to the GNU compiler.
- gh, mvn, psql, uv: `brew install gh|maven|libpq|uv` and the astral.sh installer;
  `brew services start`; the `.s.PGSQL.5432` socket error.
- java, javac, jar, javadoc, javap, jdeps, jshell, keytool: "macOS has no Java of its own:
  without a JDK the stub only shows a message"; adoptium.net and Homebrew as sources;
  `UnsupportedClassVersionError` for a class built with a newer JDK (javac).
- javadoc: `-private` includes private members (exec checks only that `Hi.html` exists);
  `index.html` is the main page.
- jdeps: "internal classes that a newer Java may remove".
- jshell: `/exit`, `/list`, `/save`, `--class-path`, and `jshell -` reading from the pipe.
- keytool: `-noprompt` trusts the certificate without asking, so the fingerprint is not
  checked; "without the keystore you cannot sign an update of your app".
- kubectl: it comes with Docker Desktop or Homebrew; `describe` shows the latest events.
- mvn: the lifecycle order compile, test, package, install; `mvnw` runs the version of Maven
  that the project wants; the folder `target`; `-DskipTests` is not mentioned on the card.
- node, npm, npx: npm and npx come with node; EACCES on `npm install -g` and the advice
  against sudo; `.exit` in the node prompt.
- pip3: the `externally-managed-environment` error of the Python of Homebrew (the help only
  shows the option `--break-system-packages` for "an EXTERNALLY-MANAGED Python installation").
- size: `__TEXT` holds the code and the constants and `__DATA` the variables (the page names
  only the segments).
- vim: vimtutor takes half an hour.
- ar: libraries made by ar hold code for one kind of processor (lipo(1) confirms that
  universal files are the way to have both).
- git apply (patch): "changes nothing when one part does not fit".
- strip: strip renews the simple signature of the compiler (the sandbox run of `strip-copy`
  executes the result, which shows it on this Mac; the page only has `-no_code_signature_warning`).
