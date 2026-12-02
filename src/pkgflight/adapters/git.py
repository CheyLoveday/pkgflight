"""Read Git metadata without invoking hooks, filters, or remote transports."""

from dataclasses import dataclass
import hashlib
import os
from pathlib import Path
import re
from selectors import DefaultSelector, EVENT_READ
import shutil
import stat
import subprocess
from time import monotonic

from ..paths import UnsafePathError, open_regular, relative_parts, validate_paths
from ..types import ErrorCode, FindingV1


MAX_GIT_OUTPUT = 16 * 1024 * 1024
MAX_SNAPSHOT_BLOB = 64 * 1024 * 1024
MAX_TRACKED_BYTES = 2 * 1024 * 1024 * 1024
GIT_TIMEOUT = 10
_OBJECT_ID = re.compile(rb"[0-9a-f]{40}")


class GitObservationError(ValueError):
    """Exact Git observations could not be established."""


@dataclass(frozen=True, slots=True)
class GitFacts:
    commit: str | None = None
    detached: bool | None = None
    tag_commit: str | None = None
    tracked_paths: tuple[str, ...] = ()
    changed_paths: tuple[str, ...] = ()
    untracked_paths: tuple[str, ...] = ()
    findings: tuple[FindingV1, ...] = ()


class _Git:
    def __init__(self, root: Path) -> None:
        search_dirs = [directory for directory in os.get_exec_path() if Path(directory).is_absolute()]
        binary = shutil.which("git", path=os.pathsep.join(search_dirs))
        if binary is None or Path(binary).resolve().is_relative_to(root):
            raise GitObservationError("a trusted Git executable is unavailable")
        self.argv = [
            binary, "--no-pager", "--no-replace-objects", "-C", str(root),
            "-c", "core.fsmonitor=false", "-c", "core.hooksPath=/dev/null",
            "-c", "core.untrackedCache=false",
        ]
        self.env = {name: value for name, value in os.environ.items() if not name.startswith("GIT_")}
        self.env.update(
            GIT_CONFIG_GLOBAL=os.devnull, GIT_CONFIG_NOSYSTEM="1", GIT_ATTR_NOSYSTEM="1",
            GIT_OPTIONAL_LOCKS="0", GIT_ALLOW_PROTOCOL="", GIT_NO_LAZY_FETCH="1",
            GIT_TERMINAL_PROMPT="0", LC_ALL="C",
        )

    def run(
        self, *args: str, missing: tuple[int, ...] = (), max_output_bytes: int = MAX_GIT_OUTPUT,
    ) -> bytes | None:
        deadline = monotonic() + GIT_TIMEOUT
        output = bytearray()
        with subprocess.Popen(
            [*self.argv, *args], env=self.env, stdin=subprocess.DEVNULL,
            stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
        ) as process:
            assert process.stdout is not None
            try:
                with DefaultSelector() as selector:
                    selector.register(process.stdout, EVENT_READ)
                    while True:
                        remaining = deadline - monotonic()
                        if remaining <= 0 or not selector.select(remaining):
                            raise GitObservationError("Git observation timed out")
                        chunk = os.read(process.stdout.fileno(), 65536)
                        if not chunk:
                            break
                        if len(output) + len(chunk) > max_output_bytes:
                            raise GitObservationError("Git observation exceeded its output limit")
                        output.extend(chunk)
                code = process.wait(timeout=max(0, deadline - monotonic()))
            except subprocess.TimeoutExpired as error:
                if process.poll() is None:
                    process.kill()
                raise GitObservationError("Git observation timed out") from error
            except (OSError, GitObservationError):
                if process.poll() is None:
                    process.kill()
                raise
        if code in missing:
            return None
        if code != 0:
            raise GitObservationError(f"Git {args[0]} failed (exit {code})")
        return bytes(output)


def _object_id(raw: bytes | None) -> str | None:
    if raw is None:
        return None
    value = raw.rstrip(b"\n")
    if not _OBJECT_ID.fullmatch(value):
        raise GitObservationError("expected a full SHA-1 Git object ID")
    return value.decode("ascii")


def _nul_items(raw: bytes | None) -> list[bytes]:
    if not raw:
        return []
    if not raw.endswith(b"\0"):
        raise GitObservationError("Git returned an incomplete path record")
    return raw[:-1].split(b"\0")


def _path(raw: bytes) -> str:
    value = raw.decode("utf-8")
    relative_parts(value)
    return value


def _index_entries(raw: bytes | None) -> tuple[dict[str, tuple[bytes, bytes]], set[str]]:
    entries = {}
    conflicts = set()
    for row in _nul_items(raw):
        metadata, raw_path = row.split(b"\t", 1)
        mode, digest, stage = metadata.split(b" ")
        path = _path(raw_path)
        if not _OBJECT_ID.fullmatch(digest) or mode not in {b"100644", b"100755", b"120000", b"160000"}:
            raise GitObservationError("unsupported index entry")
        if stage != b"0":
            conflicts.add(path)
        entries[path] = (mode, digest)
    return entries, conflicts


def _blob_matches(
    root: Path, path: str, mode: bytes, expected: bytes, allowance: int, deadline: float,
) -> tuple[bool, int]:
    with open_regular(root, path) as stream:
        before = os.fstat(stream.fileno())
        if before.st_size > allowance:
            raise GitObservationError("tracked file observations exceeded their read limit")
        digest = hashlib.sha1(f"blob {before.st_size}\0".encode("ascii"), usedforsecurity=False)
        remaining = before.st_size
        while remaining:
            if monotonic() > deadline:
                raise GitObservationError("tracked file observations timed out")
            chunk = stream.read(min(remaining, 65536))
            if not chunk:
                return False, before.st_size
            digest.update(chunk)
            remaining -= len(chunk)
        extra = stream.read(1)
        after = os.fstat(stream.fileno())
    unchanged = not extra and (
        before.st_mtime_ns, before.st_ctime_ns, before.st_size
    ) == (after.st_mtime_ns, after.st_ctime_ns, after.st_size)
    executable = bool(before.st_mode & stat.S_IXUSR)
    matches = unchanged and executable == (mode == b"100755") and digest.hexdigest().encode() == expected
    return matches, before.st_size


def inspect_git(root: Path, expected_tag: str | None) -> GitFacts:
    if os.name != "posix":
        raise GitObservationError("bounded Git inspection requires POSIX subprocess support")
    git = _Git(root)
    location = git.run("rev-parse", "--show-toplevel")
    if location is None or os.fsdecode(location.rstrip(b"\n")) != str(root):
        raise GitObservationError("the requested directory is not the Git worktree root")
    commit = _object_id(git.run("rev-parse", "--verify", "--quiet", "HEAD^{commit}", missing=(1,)))
    detached = git.run("symbolic-ref", "--quiet", "HEAD", missing=(1,)) is None
    tag_commit = None
    if expected_tag is not None:
        tag_commit = _object_id(
            git.run("rev-parse", "--verify", "--quiet", f"refs/tags/{expected_tag}^{{commit}}", missing=(1,))
        )
    tracked, changed = _index_entries(git.run("ls-files", "--stage", "-z"))
    if commit is not None:
        changed.update(map(_path, _nul_items(git.run(
            "diff-index", "--cached", "--name-only", "-z", "--no-renames", "--no-ext-diff",
            "--no-textconv", commit, "--",
        ))))
    untracked = {
        _path(item) for item in _nul_items(git.run("ls-files", "--others", "--exclude-standard", "-z"))
    }
    findings = []
    allowance = MAX_TRACKED_BYTES
    deadline = monotonic() + GIT_TIMEOUT
    for path, (mode, digest) in sorted(tracked.items()):
        if monotonic() > deadline:
            raise GitObservationError("tracked file observations timed out")
        if mode not in {b"100644", b"100755"}:
            findings.append(FindingV1(
                ErrorCode.SOURCE_UNRESOLVED, "Tracked symlink or gitlink is outside the source profile.", path,
            ))
            continue
        try:
            matches, size = _blob_matches(root, path, mode, digest, allowance, deadline)
            allowance -= size
            if not matches:
                changed.add(path)
        except FileNotFoundError:
            changed.add(path)
        except (OSError, UnsafePathError):
            findings.append(FindingV1(ErrorCode.SOURCE_UNRESOLVED, "Tracked path cannot be read safely.", path))
    if commit != _object_id(git.run("rev-parse", "--verify", "--quiet", "HEAD^{commit}", missing=(1,))):
        raise GitObservationError("Git HEAD changed during inspection")
    return GitFacts(
        commit, detached, tag_commit, tuple(sorted(tracked)), tuple(sorted(changed)),
        tuple(sorted(untracked)), tuple(findings),
    )


def _verified_blob(git: _Git, digest: bytes, maximum: int) -> bytes:
    blob = git.run("cat-file", "blob", digest.decode("ascii"), max_output_bytes=maximum)
    if blob is None:
        raise GitObservationError("Git blob was not observed")
    computed = hashlib.sha1(f"blob {len(blob)}\0".encode("ascii"), usedforsecurity=False)
    computed.update(blob)
    if computed.hexdigest().encode("ascii") != digest:
        raise GitObservationError("Git blob bytes did not match the observed object ID")
    return blob


def read_committed_file(root: Path, commit: str, path: str, *, max_bytes: int) -> bytes:
    """Read an exact regular tree entry, without conversion filters."""
    relative_parts(path)
    if not _OBJECT_ID.fullmatch(commit.encode("ascii")) or max_bytes < 1:
        raise GitObservationError("invalid exact Git file request")
    git = _Git(root.resolve(strict=True))
    rows = _nul_items(git.run("ls-tree", "-r", "-z", "--full-tree", commit, "--", f":(literal){path}"))
    if len(rows) != 1:
        raise GitObservationError("Git tree entry is unavailable")
    details, raw_path = rows[0].split(b"\t", 1)
    mode, kind, digest = details.split(b" ")
    if _path(raw_path) != path or kind != b"blob" or mode not in {b"100644", b"100755"}:
        raise GitObservationError("expected an exact regular Git entry")
    if not _OBJECT_ID.fullmatch(digest):
        raise GitObservationError("invalid Git blob identity")
    return _verified_blob(git, digest, max_bytes)


def repository_origin(root: Path) -> str:
    """Observe the locally configured origin without contacting GitHub or a remote."""
    output = _Git(root.resolve(strict=True)).run("config", "--local", "--get", "remote.origin.url",
                                               max_output_bytes=4096, missing=(1,))
    if output is None:
        raise GitObservationError("repository origin is unavailable")
    return output.decode("utf-8").removesuffix("\n")


def copy_committed_source(root: Path, commit: str, destination: Path) -> str:
    """Copy exact regular blob bytes from a reviewed commit into a fresh directory."""
    if not re.fullmatch(r"[0-9a-f]{40}", commit):
        raise GitObservationError("source snapshot requires an exact Git SHA")
    git = _Git(root.resolve(strict=True))
    entries = {}
    tree = git.run("ls-tree", "-r", "-z", "--full-tree", commit)
    for item in _nul_items(tree):
        metadata, raw_path = item.split(b"\t", 1)
        mode, kind, digest = metadata.split(b" ")
        path = _path(raw_path)
        if kind != b"blob" or mode not in {b"100644", b"100755"} or not _OBJECT_ID.fullmatch(digest):
            raise GitObservationError("source snapshot contains a non-regular Git entry")
        if path in entries:
            raise GitObservationError("source snapshot contains a duplicate path")
        entries[path] = (mode, digest)
    paths = validate_paths(entries)
    destination.mkdir(mode=0o700)
    available = MAX_TRACKED_BYTES
    for path in paths:
        mode, digest = entries[path]
        blob = _verified_blob(git, digest, min(available, MAX_SNAPSHOT_BLOB))
        target = destination.joinpath(*relative_parts(path))
        target.parent.mkdir(parents=True, exist_ok=True)
        with target.open("xb") as stream:
            stream.write(blob)
        target.chmod(0o700 if mode == b"100755" else 0o600)
        available -= len(blob)
    assert tree is not None
    return "sha256:" + hashlib.sha256(tree).hexdigest()
