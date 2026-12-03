"""Tests for `leva.verify` exec and skip modes (T-7.3, D-016, D-059): real sandbox-exec."""

from __future__ import annotations

import os
import socket
from collections.abc import Iterator, Mapping
from itertools import count
from pathlib import Path

import pytest

from leva.content import ExampleSpec, VerifyMode, VerifySpec
from leva.model import VerificationError
from leva.verify import (
    SANDBOX_PROFILE,
    Verifier,
    VerifyResult,
)

SANDBOX_EXEC = "/usr/bin/sandbox-exec"


def spec(
    cmd: str,
    *,
    mode: VerifyMode = "exec",
    example_id: str = "demo-example",
    setup: str = "",
    bind: Mapping[str, str] | None = None,
    expect_exit: int = 0,
    stdout_contains: tuple[str, ...] = (),
    stdout_regex: str | None = None,
    files_exist: tuple[str, ...] = (),
    reason: str | None = None,
    min_macos: str | None = None,
) -> ExampleSpec:
    verify = VerifySpec(
        mode=mode,
        setup=setup,
        bind=bind or {},
        expect_exit=expect_exit,
        stdout_contains=stdout_contains,
        stdout_regex=stdout_regex,
        files_exist=files_exist,
        reason=reason,
        min_macos=min_macos,
    )
    return ExampleSpec(example_id, "Demo", cmd, verify)


def make_verifier(
    workdir: Path,
    *,
    timeout: float = 10.0,
    sandbox_exec: str = SANDBOX_EXEC,
    allow_unsandboxed: bool = False,
    macos: str = "15.1",
) -> Verifier:
    ticks = count()
    return Verifier(
        None,
        workdir=workdir,
        timeout=timeout,
        sandbox_exec=sandbox_exec,
        allow_unsandboxed=allow_unsandboxed,
        macos=macos,
        clock=lambda: float(next(ticks)),
    )


@pytest.fixture
def workdir(tmp_path: Path) -> Path:
    return tmp_path / "work"


@pytest.fixture
def verifier(workdir: Path) -> Verifier:
    return make_verifier(workdir)


def run(verifier: Verifier, example: ExampleSpec) -> VerifyResult:
    return verifier.verify("demo", example)


def home_of(workdir: Path, example_id: str = "demo-example") -> Path:
    return (workdir / example_id / "home").resolve()


# --- pass and assertions -----------------------------------------------------------------------


def test_exec_passes_when_every_assertion_holds(verifier: Verifier, workdir: Path) -> None:
    example = spec(
        "echo hello > out.txt && cat out.txt",
        stdout_contains=("hello",),
        stdout_regex=r"^hel+o$",
        files_exist=("out.txt",),
    )

    result = run(verifier, example)

    assert result == VerifyResult("demo-example", "pass", "ok", 1.0)
    assert (home_of(workdir) / "out.txt").read_text() == "hello\n"


def test_exec_fails_on_an_unexpected_exit_status(verifier: Verifier) -> None:
    result = run(verifier, spec("exit 3"))

    assert (result.status, result.detail) == ("fail", "exit 3, expected 0")


def test_exec_passes_with_the_expected_non_zero_exit(verifier: Verifier) -> None:
    assert run(verifier, spec("exit 3", expect_exit=3)).status == "pass"


def test_exec_fails_when_stdout_lacks_a_substring(verifier: Verifier) -> None:
    result = run(verifier, spec("echo abc", stdout_contains=("abc", "xyz")))

    assert (result.status, result.detail) == ("fail", "stdout lacks 'xyz'")


def test_exec_fails_when_stdout_does_not_match_the_regex(verifier: Verifier) -> None:
    result = run(verifier, spec("echo abc", stdout_regex=r"^\d+$"))

    assert (result.status, result.detail) == ("fail", "stdout does not match '^\\\\d+$'")


def test_exec_regex_is_searched_in_multiline_mode(verifier: Verifier) -> None:
    result = run(verifier, spec("printf 'a\\nb\\n'", stdout_regex=r"^b$"))

    assert result.status == "pass"


def test_exec_fails_when_an_expected_file_is_missing(verifier: Verifier) -> None:
    result = run(verifier, spec("touch a", files_exist=("a", "dir/b")))

    assert (result.status, result.detail) == ("fail", "missing file: dir/b")


def test_exec_checks_the_exit_status_before_the_output(verifier: Verifier) -> None:
    result = run(verifier, spec("echo abc; exit 1", stdout_contains=("xyz",)))

    assert result.detail == "exit 1, expected 0"


def test_exec_failure_detail_ends_with_the_first_stderr_line(verifier: Verifier) -> None:
    result = run(verifier, spec("echo first >&2; echo second >&2; exit 2"))

    assert result.detail == "exit 2, expected 0: first"


# --- setup and placeholders --------------------------------------------------------------------


def test_setup_runs_first_and_placeholders_come_from_bind(verifier: Verifier) -> None:
    example = spec(
        "cat {{file}}",
        setup="mkdir -p dir && echo data > dir/a.txt",
        bind={"file": "dir/a.txt"},
        stdout_contains=("data",),
    )

    assert run(verifier, example).status == "pass"


def test_bind_values_are_substituted_literally(verifier: Verifier) -> None:
    example = spec(
        "ls {{files}}",
        setup="touch a b",
        bind={"files": "a b"},
        stdout_regex=r"^a$\n^b$",
    )

    assert run(verifier, example).status == "pass"


def test_a_failing_setup_fails_without_running_the_command(
    verifier: Verifier, workdir: Path
) -> None:
    result = run(verifier, spec("touch ran", setup="echo broken >&2; exit 4"))

    assert (result.status, result.detail) == ("fail", "setup failed: exit 4: broken")
    assert not (home_of(workdir) / "ran").exists()


def test_an_unbound_placeholder_fails_before_anything_runs(
    verifier: Verifier, workdir: Path
) -> None:
    result = run(verifier, spec("cat {{file}} {{other}}", setup="touch ran", bind={"file": "x"}))

    assert (result.status, result.detail) == ("fail", "unbound placeholder: other")
    assert not workdir.exists()


# --- isolation ---------------------------------------------------------------------------------


def test_home_cwd_and_tmpdir_are_inside_the_sandbox(verifier: Verifier, workdir: Path) -> None:
    example = spec('echo "$HOME|$PWD|$TMPDIR"')

    result = run(verifier, example)

    home = home_of(workdir)
    assert result.status == "pass"
    out = (workdir / "demo-example" / "cmd.stdout").read_text()
    assert out == f"{home}|{home}|{home.parent / 'tmp'}\n"


def test_the_environment_is_minimal(
    verifier: Verifier, workdir: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("LEVA_SECRET_FOR_TEST", "leak")

    result = run(verifier, spec("env"))

    assert result.status == "pass"
    seen = dict(
        line.split("=", 1)
        for line in (workdir / "demo-example" / "cmd.stdout").read_text().splitlines()
    )
    assert "LEVA_SECRET_FOR_TEST" not in seen
    assert "LEVA_HOME" not in seen
    assert seen["PATH"] == "/usr/bin:/bin:/usr/sbin:/sbin"
    assert seen["LC_ALL"] == "en_US.UTF-8"
    assert seen["HOME"] == str(home_of(workdir))


def test_the_real_home_is_not_touched(verifier: Verifier) -> None:
    real_home = Path(os.environ["HOME"])
    real_home.mkdir(parents=True, exist_ok=True)

    result = run(verifier, spec("echo x > ~/marker && ls ~", stdout_contains=("marker",)))

    assert result.status == "pass"
    assert not (real_home / "marker").exists()


def test_a_write_outside_the_sandbox_is_denied(verifier: Verifier, tmp_path: Path) -> None:
    target = tmp_path / "outside.txt"

    result = run(verifier, spec(f"echo x > '{target}'"))

    assert result.status == "fail"
    assert result.detail.startswith("exit 1, expected 0: ")
    assert "operation not permitted" in result.detail
    assert not target.exists()


def test_a_write_to_another_example_directory_is_denied(verifier: Verifier, workdir: Path) -> None:
    neighbour = workdir / "other-example"
    neighbour.mkdir(parents=True)

    result = run(verifier, spec(f"touch '{neighbour.resolve()}/x'"))

    assert result.status == "fail"
    assert not (neighbour / "x").exists()


def test_writes_to_dev_null_are_allowed(verifier: Verifier) -> None:
    assert run(verifier, spec("echo x > /dev/null")).status == "pass"


def test_signals_to_other_processes_are_denied(verifier: Verifier) -> None:
    result = run(verifier, spec(f"kill -0 {os.getpid()}"))

    assert result.status == "fail"
    assert "operation not permitted" in result.detail


def test_signals_to_own_children_are_allowed(verifier: Verifier) -> None:
    assert run(verifier, spec("sleep 30 & kill $!; wait")).status == "pass"


def test_stdin_is_dev_null(verifier: Verifier) -> None:
    result = run(verifier, spec("cat; echo done", stdout_regex=r"\Adone\n\Z"))

    assert result.status == "pass"


@pytest.fixture
def listener() -> Iterator[socket.socket]:
    server = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    server.bind(("127.0.0.1", 0))
    server.listen(1)
    server.setblocking(False)
    try:
        yield server
    finally:
        server.close()


def accepted(server: socket.socket) -> bool:
    try:
        connection, _ = server.accept()
    except BlockingIOError:
        return False
    connection.close()
    return True


@pytest.mark.enable_socket
def test_tcp_connect_to_a_local_listener_is_denied(
    verifier: Verifier, listener: socket.socket
) -> None:
    port = listener.getsockname()[1]

    result = run(verifier, spec(f"/usr/bin/nc -z -w 2 127.0.0.1 {port}"))

    assert result.status == "fail"
    assert not accepted(listener)


@pytest.mark.enable_socket
def test_the_same_connect_succeeds_unsandboxed(workdir: Path, listener: socket.socket) -> None:
    verifier = make_verifier(
        workdir, sandbox_exec="/nonexistent/sandbox-exec", allow_unsandboxed=True
    )
    port = listener.getsockname()[1]

    result = run(verifier, spec(f"/usr/bin/nc -z -w 2 127.0.0.1 {port}"))

    assert result.status == "pass"
    assert accepted(listener)


# --- sandbox availability, timeout, fresh directory --------------------------------------------


def test_a_missing_sandbox_fails_closed(workdir: Path) -> None:
    verifier = make_verifier(workdir, sandbox_exec="/nonexistent/sandbox-exec")

    result = run(verifier, spec("touch ran"))

    assert (result.status, result.detail) == ("fail", "os sandbox unavailable")
    assert not workdir.exists()


def test_allow_unsandboxed_runs_without_the_sandbox(workdir: Path) -> None:
    verifier = make_verifier(
        workdir, sandbox_exec="/nonexistent/sandbox-exec", allow_unsandboxed=True
    )

    assert run(verifier, spec("echo ok", stdout_contains=("ok",))).status == "pass"


def test_a_command_over_the_timeout_is_killed_with_its_children(workdir: Path) -> None:
    verifier = make_verifier(workdir, timeout=0.5)

    result = run(verifier, spec("sleep 30 & echo $! > pid; sleep 30"))

    assert (result.status, result.detail) == ("fail", "timed out after 0.5s")
    child = int((home_of(workdir) / "pid").read_text())
    with pytest.raises(ProcessLookupError):
        os.kill(child, 0)


def test_a_setup_over_the_timeout_fails(workdir: Path) -> None:
    verifier = make_verifier(workdir, timeout=0.5)

    result = run(verifier, spec("touch ran", setup="sleep 30"))

    assert (result.status, result.detail) == ("fail", "setup timed out after 0.5s")


def test_each_run_starts_from_a_fresh_directory(verifier: Verifier, workdir: Path) -> None:
    run(verifier, spec("touch leftover"))

    result = run(verifier, spec("ls", stdout_regex=r"\A\Z"))

    assert result.status == "pass"


def test_a_long_output_does_not_break_the_run(verifier: Verifier, workdir: Path) -> None:
    result = run(verifier, spec("yes | head -c 3000000", stdout_contains=("y\ny",)))

    assert result.status == "pass"
    assert (workdir / "demo-example" / "cmd.stdout").stat().st_size == 3_000_000


# --- skip, min_macos, modes --------------------------------------------------------------------


def test_skip_mode_returns_the_reason_without_running(verifier: Verifier, workdir: Path) -> None:
    result = run(verifier, spec("touch ran", mode="skip", reason="needs a disk"))

    assert result == VerifyResult("demo-example", "skip", "needs a disk", 1.0)
    assert not workdir.exists()


@pytest.mark.parametrize(
    ("min_macos", "status"),
    [("15.2", "skip"), ("16", "skip"), ("15.1", "pass"), ("15", "pass"), ("14.9.9", "pass")],
)
def test_min_macos_above_the_current_version_skips(
    verifier: Verifier, min_macos: str, status: str
) -> None:
    result = run(verifier, spec("true", min_macos=min_macos))

    assert result.status == status
    if status == "skip":
        assert result.detail == f"needs macOS {min_macos}"


def test_static_mode_is_not_handled_by_the_exec_verifier(verifier: Verifier) -> None:
    with pytest.raises(ValueError, match=r"^verify mode static is not supported yet$"):
        run(verifier, spec("ls", mode="static"))


def test_the_profile_denies_network_writes_and_signals() -> None:
    assert "(deny network*)" in SANDBOX_PROFILE
    assert "(deny file-write*)" in SANDBOX_PROFILE
    assert "(deny signal (target others))" in SANDBOX_PROFILE
    assert '(subpath (param "SANDBOX"))' in SANDBOX_PROFILE


# --- errors ------------------------------------------------------------------------------------


@pytest.mark.parametrize("timeout", [0.0, -1.0])
def test_a_non_positive_timeout_is_rejected(workdir: Path, timeout: float) -> None:
    with pytest.raises(ValueError, match=r"^timeout must be positive$"):
        make_verifier(workdir, timeout=timeout)


def test_a_workdir_that_cannot_be_created_raises(tmp_path: Path) -> None:
    blocker = tmp_path / "file"
    blocker.write_text("not a directory")
    verifier = make_verifier(blocker / "work")

    with pytest.raises(VerificationError, match=r"^cannot prepare sandbox: ") as info:
        run(verifier, spec("true"))

    assert isinstance(info.value.__cause__, OSError)


def test_a_sandbox_binary_that_cannot_start_raises(workdir: Path, tmp_path: Path) -> None:
    fake = tmp_path / "sandbox-exec"
    fake.write_text("not executable")
    verifier = make_verifier(workdir, sandbox_exec=str(fake))

    with pytest.raises(VerificationError, match=rf"^cannot start: {fake}$") as info:
        run(verifier, spec("true"))

    assert isinstance(info.value.__cause__, OSError)
