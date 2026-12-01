"""Run an explicitly authorised argv in a bounded POSIX process group."""

from collections.abc import Mapping
from contextlib import closing
from dataclasses import dataclass
import errno
import hashlib
import os
from pathlib import Path
import re
import select
from selectors import DefaultSelector, EVENT_READ
import shutil
import signal
import subprocess
import sys
from time import monotonic, sleep

from ..gates.evaluate import GateFact, GateReason
from ..reports import json_text
from ..types import GateStatus, require_command_id


DEFAULT_OUTPUT_BYTES = 256 * 1024
_SAFE_ENV = frozenset({"LANG", "LC_ALL", "LC_CTYPE", "TZ"})
_SHELL_PROGRAMS = frozenset({"sh", "ash", "bash", "dash", "zsh", "fish", "ksh", "csh", "tcsh", "env"})
_SECRET_NAME = re.compile(r"TOKEN|SECRET|PASSWORD|API_?KEY|PRIVATE_?KEY|CREDENTIAL", re.IGNORECASE)
_SECRET_VALUE = re.compile(
    r"gh[pousr]_[A-Za-z0-9]{20,}|github_pat_[A-Za-z0-9_]{30,}"
    r"|pypi-[A-Za-z0-9_-]{20,}|-----BEGIN [^-\n]*PRIVATE KEY-----.*?-----END [^-\n]*PRIVATE KEY-----",
    re.DOTALL,
)


def _digest(data: bytes) -> str:
    return "sha256:" + hashlib.sha256(data).hexdigest()


@dataclass(frozen=True, slots=True)
class CheckCommand:
    command_id: str
    argv: tuple[str, ...]
    timeout_seconds: int
    required: bool

    def __post_init__(self) -> None:
        if not isinstance(self.argv, (tuple, list)) or len(self.argv) < 2 or not all(
            isinstance(value, str) and value and "\0" not in value for value in self.argv
        ):
            raise ValueError("a check requires a NUL-free argv array")
        require_command_id(self.command_id)
        if type(self.timeout_seconds) is not int or not 1 <= self.timeout_seconds <= 3600:
            raise ValueError("check timeout must be 1–3600 seconds")
        if type(self.required) is not bool:
            raise ValueError("check requirement must be Boolean")
        object.__setattr__(self, "argv", tuple(self.argv))

    @property
    def argv_sha256(self) -> str:
        return _digest(json_text({"argv": self.argv}).encode("utf-8"))


@dataclass(frozen=True, slots=True)
class CommandObservation:
    command: CheckCommand
    status: GateStatus
    reason: GateReason
    exit_code: int | None = None
    signal_number: int | None = None
    truncated_stream: str | None = None
    stdout: str = ""
    stderr: str = ""
    duration_ms: int = 0

    def to_dict(self) -> dict:
        return {
            "command_id": self.command.command_id,
            "argv_sha256": self.command.argv_sha256,
            "required": self.command.required,
            "timeout_seconds": self.command.timeout_seconds,
            "status": self.status.value,
            "reason_code": self.reason.value,
            "exit_code": self.exit_code,
            "signal_number": self.signal_number,
            "truncated_stream": self.truncated_stream,
            "stdout_sha256": _digest(self.stdout.encode("utf-8")),
            "stderr_sha256": _digest(self.stderr.encode("utf-8")),
        }

    def evidence_bytes(self) -> bytes:
        return json_text(self.to_dict()).encode("utf-8")

    def gate_fact(self) -> GateFact:
        return GateFact(
            self.status, self.reason, f"Command {self.command.command_id} ended with {self.reason.value}.",
            (_digest(self.evidence_bytes()),),
        )


class OutputLimit(Exception):
    pass


def _kill_group(process: subprocess.Popen, *, leader_exited: bool = False) -> None:
    try:
        os.killpg(process.pid, signal.SIGKILL)
    except ProcessLookupError:
        pass
    except PermissionError:
        # Darwin can return EPERM for a group containing only its exited leader.
        # A group with a live same-user member receives the signal.
        if not leader_exited or sys.platform != "darwin":
            raise


def _observe_exit(pid: int, deadline: float) -> None:
    """Wait for exit without reaping the leader or releasing its group ID."""
    if hasattr(os, "waitid"):
        while os.waitid(os.P_PID, pid, os.WEXITED | os.WNOWAIT | os.WNOHANG) is None:
            remaining = deadline - monotonic()
            if remaining <= 0:
                raise TimeoutError
            sleep(min(0.02, remaining))
        return
    if not hasattr(select, "kqueue"):
        raise OSError("no non-reaping process exit observer")
    watch = select.kevent(
        pid, filter=select.KQ_FILTER_PROC, flags=select.KQ_EV_ADD | select.KQ_EV_ONESHOT,
        fflags=select.KQ_NOTE_EXIT,
    )
    with closing(select.kqueue()) as queue:
        try:
            events = queue.control([watch], 1, max(0, deadline - monotonic()))
        except ProcessLookupError:
            return
    if not events:
        raise TimeoutError
    event = events[0]
    if event.flags & select.KQ_EV_ERROR:
        # The owned leader can exit before Darwin installs the filter.
        if event.data != errno.ESRCH:
            raise OSError(event.data, "cannot observe child process exit")
    elif not event.fflags & select.KQ_NOTE_EXIT:
        raise OSError("child exit notification is invalid")


def _read_process(
    process: subprocess.Popen, deadline: float, maximum: int,
) -> tuple[dict[str, bytearray], int]:
    buffers = {"stdout": bytearray(), "stderr": bytearray()}
    assert process.stdout is not None and process.stderr is not None
    try:
        with DefaultSelector() as selector:
            selector.register(process.stdout, EVENT_READ, "stdout")
            selector.register(process.stderr, EVENT_READ, "stderr")
            while selector.get_map():
                remaining = deadline - monotonic()
                if remaining <= 0 or not (events := selector.select(remaining)):
                    raise TimeoutError
                for key, _ in events:
                    chunk = os.read(key.fileobj.fileno(), 65536)
                    if not chunk:
                        selector.unregister(key.fileobj)
                        continue
                    buffer = buffers[key.data]
                    if len(buffer) + len(chunk) > maximum:
                        raise OutputLimit(key.data)
                    buffer.extend(chunk)
        _observe_exit(process.pid, deadline)
        _kill_group(process, leader_exited=True)
        return buffers, process.wait(timeout=max(0, deadline - monotonic()))
    except ChildProcessError:
        raise  # An externally reaped PID is no longer safe to signal.
    except BaseException:
        _kill_group(process)
        raise


def run_process(
    argv: tuple[str, ...], cwd: Path, env: Mapping[str, str], *, deadline: float, max_output_bytes: int,
) -> tuple[dict[str, bytearray], int]:
    """Run a trusted explicit argv with the common bounded process-group cleanup."""
    with subprocess.Popen(
        argv, cwd=cwd, env=env, shell=False, stdin=subprocess.DEVNULL,
        stdout=subprocess.PIPE, stderr=subprocess.PIPE, start_new_session=True, close_fds=True,
    ) as process:
        return _read_process(process, deadline, max_output_bytes)


def _redact(buffer: bytearray, environment: Mapping[str, str]) -> str:
    text = buffer.decode("utf-8", errors="replace")
    values = {
        value for name, value in environment.items() if _SECRET_NAME.search(name) and len(value) >= 4
    }
    for value in sorted(values, key=lambda value: (-len(value), value)):
        text = text.replace(value, "[REDACTED]")
    return _SECRET_VALUE.sub("[REDACTED]", text)


def has_sensitive_arguments(command: CheckCommand) -> bool:
    environment = os.environ
    return any(_redact(bytearray(value.encode("utf-8")), environment) != value for value in command.argv)


def run_check(
    command: CheckCommand, cwd: Path, *, approved: bool,
    allow_env: tuple[str, ...] = (), tool_directories: tuple[Path, ...] | None = None,
    max_output_bytes: int = DEFAULT_OUTPUT_BYTES,
) -> CommandObservation:
    """Execute a reviewed command in caller-prepared scratch space."""
    if approved is not True:
        return CommandObservation(command, GateStatus.SKIP, GateReason.COMMAND_NOT_APPROVED)
    if not 1 <= max_output_bytes <= 16 * 1024 * 1024:
        raise ValueError("invalid command output limit")
    if not set(allow_env).issubset(_SAFE_ENV):
        raise ValueError("the command environment allowlist contains a protected key")
    if os.name != "posix":
        return CommandObservation(command, GateStatus.ERROR, GateReason.EXECUTION_ERROR)
    name = command.argv[0]
    if not re.fullmatch(r"[A-Za-z0-9_.-]+", name) or name in _SHELL_PROGRAMS:
        return CommandObservation(command, GateStatus.ERROR, GateReason.EXECUTABLE_UNAVAILABLE)
    default_tools = (Path(sys.executable).parent, *(Path(path) for path in os.defpath.split(os.pathsep)))
    search = default_tools if tool_directories is None else tool_directories
    try:
        origin = cwd.resolve(strict=True)
        if not search or any(not path.is_absolute() or path.resolve().is_relative_to(origin) for path in search):
            raise ValueError("trusted tools must be outside the command working directory")
        path_env = os.pathsep.join(map(str, search))
        binary = shutil.which(name, path=path_env)
        if binary is None or Path(binary).resolve().is_relative_to(origin):
            return CommandObservation(command, GateStatus.ERROR, GateReason.EXECUTABLE_UNAVAILABLE)
    except (OSError, RuntimeError):
        return CommandObservation(command, GateStatus.ERROR, GateReason.EXECUTABLE_UNAVAILABLE)

    parent = os.environ.copy()
    env = {key: parent[key] for key in allow_env if key in parent}
    env.update(PATH=path_env, PYTHONNOUSERSITE="1", PYTHONDONTWRITEBYTECODE="1", PIP_NO_INDEX="1")
    start = monotonic()
    try:
        buffers, code = run_process((binary, *command.argv[1:]), origin, env,
                                    deadline=start + command.timeout_seconds, max_output_bytes=max_output_bytes)
    except (TimeoutError, subprocess.TimeoutExpired):
        return CommandObservation(command, GateStatus.ERROR, GateReason.COMMAND_TIMEOUT,
                                  duration_ms=int((monotonic() - start) * 1000))
    except OutputLimit as error:
        return CommandObservation(command, GateStatus.ERROR, GateReason.OUTPUT_LIMIT,
                                  truncated_stream=error.args[0], duration_ms=int((monotonic() - start) * 1000))
    except OSError:
        return CommandObservation(command, GateStatus.ERROR, GateReason.EXECUTION_ERROR)

    duration = int((monotonic() - start) * 1000)
    if code < 0:
        status, reason = GateStatus.ERROR, GateReason.COMMAND_SIGNAL
    elif code:
        status, reason = GateStatus.FAIL, GateReason.CHECK_FAILED
    else:
        status, reason = GateStatus.PASS, GateReason.OK
    return CommandObservation(
        command, status, reason, exit_code=code if code >= 0 else None, signal_number=-code if code < 0 else None,
        stdout=_redact(buffers["stdout"], parent), stderr=_redact(buffers["stderr"], parent), duration_ms=duration,
    )
