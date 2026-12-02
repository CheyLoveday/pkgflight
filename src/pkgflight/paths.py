"""Root-anchored path checks and atomic report writes on POSIX."""

from collections.abc import Iterable, Iterator, Mapping
from contextlib import contextmanager
import os
from pathlib import Path
import shutil
import stat
from typing import BinaryIO
from uuid import uuid4

from .types import normalize_repo_path


MAX_PATH_DEPTH = 64


class UnsafePathError(ValueError):
    """The supplied path crosses a boundary or has an ambiguous spelling."""


def relative_parts(value: str) -> tuple[str, ...]:
    try:
        parts = tuple(normalize_repo_path(value).split("/"))
    except ValueError as error:
        raise UnsafePathError(str(error)) from error
    if len(parts) > MAX_PATH_DEPTH:
        raise UnsafePathError("path exceeds the maximum depth")
    return parts


def validate_paths(values: Iterable[str], *, portable: bool = True) -> tuple[str, ...]:
    paths: set[str] = set()
    folded_prefixes: dict[str, str] = {}
    for value in values:
        parts = relative_parts(value)
        if value in paths:
            raise UnsafePathError("duplicate path")
        paths.add(value)
        if portable:
            prefix = ""
            for component in parts:
                prefix = f"{prefix}/{component}" if prefix else component
                if folded_prefixes.setdefault(prefix.casefold(), prefix) != prefix:
                    raise UnsafePathError("case-folded path collision")
    return tuple(sorted(paths))


@contextmanager
def _directory(absolute: Path, tail: tuple[str, ...] = ()) -> Iterator[int]:
    if not absolute.is_absolute():
        raise ValueError("the filesystem root must be absolute")
    if os.name != "posix" or not hasattr(os, "O_NOFOLLOW") or os.open not in os.supports_dir_fd:
        raise UnsafePathError("this platform cannot enforce no-follow traversal")
    flags = os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW
    descriptor = os.open(absolute.anchor, flags)
    try:
        for part in (*absolute.parts[1:], *tail):
            child = os.open(part, flags, dir_fd=descriptor)
            os.close(descriptor)
            descriptor = child
        yield descriptor
    finally:
        os.close(descriptor)


@contextmanager
def open_regular(root: Path, relative: str) -> Iterator[BinaryIO]:
    """Open one regular file through pinned, no-follow parent directories."""
    parts = relative_parts(relative)
    with _directory(root.resolve(strict=True), parts[:-1]) as directory:
        descriptor = os.open(
            parts[-1], os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK, dir_fd=directory,
        )
        with os.fdopen(descriptor, "rb") as stream:
            info = os.fstat(stream.fileno())
            if not stat.S_ISREG(info.st_mode) or info.st_nlink != 1:
                raise UnsafePathError("expected an unaliased regular file")
            yield stream


def read_bytes(root: Path, relative: str, *, max_bytes: int) -> bytes:
    if max_bytes < 1:
        raise ValueError("read limit must be positive")
    with open_regular(root, relative) as stream:
        content = stream.read(max_bytes + 1)
    if len(content) > max_bytes:
        raise UnsafePathError("file exceeds the read limit")
    return content


def write_output(output: Path, source_root: Path, content: bytes, *, replace: bool = False) -> None:
    """Publish a regular report atomically outside the supplied project root."""
    output = Path(os.path.abspath(output))
    relative_parts(output.name)
    source = source_root.resolve(strict=True)
    if output.is_relative_to(source):
        raise UnsafePathError("output must be outside the source tree")
    with _directory(output.parent) as directory:
        if replace:
            try:
                existing = os.stat(output.name, dir_fd=directory, follow_symlinks=False)
            except FileNotFoundError:
                existing = None
            if existing is not None and (
                not stat.S_ISREG(existing.st_mode) or existing.st_nlink != 1
            ):
                raise UnsafePathError("replacement requires an unaliased regular file")
        temporary = f".pkgflight-{uuid4().hex}.tmp"
        descriptor = os.open(
            temporary, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW,
            0o600, dir_fd=directory,
        )
        try:
            with os.fdopen(descriptor, "wb") as stream:
                stream.write(content)
                stream.flush()
                os.fsync(stream.fileno())
            if replace:
                os.replace(temporary, output.name, src_dir_fd=directory, dst_dir_fd=directory)
            else:
                os.link(temporary, output.name, src_dir_fd=directory, dst_dir_fd=directory,
                        follow_symlinks=False)
        finally:
            try:
                os.unlink(temporary, dir_fd=directory)
            except FileNotFoundError:
                pass


def create_output_directory(output: Path, source_root: Path, *, allow_empty: bool = False) -> None:
    """Create the requested evidence directory without following a symlink."""
    output = Path(os.path.abspath(output))
    relative_parts(output.name)
    if output.is_relative_to(source_root.resolve(strict=True)):
        raise UnsafePathError("output must be outside the source tree")
    with _directory(output.parent) as parent:
        try:
            os.mkdir(output.name, mode=0o700, dir_fd=parent)
        except FileExistsError:
            if not allow_empty:
                raise
            directory = os.open(output.name, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW, dir_fd=parent)
            try:
                if os.listdir(directory):
                    raise FileExistsError("existing evidence directory is not empty")
            finally:
                os.close(directory)


@contextmanager
def _new_output_parent(output: Path, source_root: Path) -> Iterator[tuple[Path, int]]:
    output = Path(os.path.abspath(output))
    relative_parts(output.name)
    if output.is_relative_to(source_root.resolve(strict=True)):
        raise UnsafePathError("output must be outside the source tree")
    with _directory(output.parent) as parent:
        try:
            os.stat(output.name, dir_fd=parent, follow_symlinks=False)
        except FileNotFoundError:
            yield output, parent
        else:
            raise FileExistsError("artifact output already exists")


def require_new_output(output: Path, source_root: Path) -> None:
    with _new_output_parent(output, source_root):
        pass


def publish_new_output(output: Path, source_root: Path, files: Mapping[str, bytes]) -> None:
    """Write a validated batch to an exclusively owned directory."""
    for name in files:
        if len(relative_parts(name)) != 1:
            raise UnsafePathError("artifact output must have a single path component")
    with _new_output_parent(output, source_root) as (target, parent):
        os.mkdir(target.name, 0o700, dir_fd=parent)
        try:
            directory = os.open(target.name, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW, dir_fd=parent)
            try:
                created = []
                try:
                    for name, content in files.items():
                        descriptor = os.open(name, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW,
                                             0o600, dir_fd=directory)
                        created.append(name)
                        with os.fdopen(descriptor, "wb") as stream:
                            stream.write(content)
                            stream.flush()
                            os.fsync(stream.fileno())
                except BaseException:
                    for name in created:
                        os.unlink(name, dir_fd=directory)
                    raise
            finally:
                os.close(directory)
        except BaseException:
            os.rmdir(target.name, dir_fd=parent)
            raise


def _bundle_members(files: Mapping[str, bytes]) -> dict[str, dict[str, bytes]]:
    grouped: dict[str, dict[str, bytes]] = {}
    for relative in validate_paths(files):
        parts = relative_parts(relative)
        if len(parts) != 2 or parts[0] not in {"artifacts", "receipts"}:
            raise UnsafePathError("invalid bundle member")
        folder, filename = parts
        grouped.setdefault(folder, {})[filename] = files[relative]
    return grouped


def publish_new_bundle(output: Path, source_root: Path, files: Mapping[str, bytes], manifest: bytes) -> None:
    """Claim a fresh bundle directory and publish its manifest as the final atomic write."""
    grouped = _bundle_members(files)
    with _new_output_parent(output, source_root) as (target, parent):
        os.mkdir(target.name, 0o700, dir_fd=parent)
        try:
            for folder, members in grouped.items():
                publish_new_output(target / folder, source_root, members)
            write_output(target / "candidate.json", source_root, manifest)
        except BaseException:
            shutil.rmtree(target.name, dir_fd=parent)
            raise


def publish_checkpoint_bundle(
    output: Path, source_root: Path, files: Mapping[str, bytes], manifest: bytes, checkpoint: str,
) -> None:
    """Publish into the claimed checkpoint root. Its manifest is the commit marker."""
    grouped = _bundle_members(files)
    target = Path(os.path.abspath(output))
    if target.is_relative_to(source_root.resolve(strict=True)):
        raise UnsafePathError("output must be outside the source tree")
    with _directory(target) as directory:
        if set(os.listdir(directory)) != {checkpoint}:
            raise UnsafePathError("unexpected checkpoint directory contents")
        created = []
        try:
            for folder, members in grouped.items():
                publish_new_output(target / folder, source_root, members)
                created.append(folder)
            write_output(target / "candidate.json", source_root, manifest)
        except BaseException:
            for folder in created:
                shutil.rmtree(folder, dir_fd=directory)
            raise
