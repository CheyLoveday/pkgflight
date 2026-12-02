"""Bounded, non-extracting verification of the exact wheel and sdist bytes."""

import base64
from collections.abc import Iterable, Mapping
import csv
from dataclasses import dataclass, field
from fnmatch import fnmatchcase
import gzip
import hashlib
import io
from pathlib import PurePosixPath
import stat
import struct
import tarfile
import zipfile
import zlib

from ..gates.evaluate import GateFact, GateReason
from ..gates.source import digest_bytes, source_json_bytes
from ..paths import relative_parts
from ..types import GateStatus
from .builder import ArtifactFile, BuildReceipt, MAX_ARTIFACT_BYTES


_MAX_EXPANDED = 256 * 1024 * 1024
_MAX_CAPTURE = 8 * 1024 * 1024
_MAX_PATH = 1024
_MAX_MEMBERS = 20_000
_CHUNK = 64 * 1024
_HASHES = ("sha256", "sha384", "sha512")
_PRIVATE = frozenset({".env", ".git", ".venv", "__pycache__", ".pytest_cache", ".netrc", ".pypirc"})
_WHEEL_METADATA = frozenset({"METADATA", "WHEEL", "RECORD", "entry_points.txt"})


@dataclass(frozen=True, slots=True)
class ArchiveIssue:
    code: str
    member: str | None = None


class _ArchiveError(ValueError):
    def __init__(self, code: str, member: str | None = None) -> None:
        self.issue = ArchiveIssue(code, member[:_MAX_PATH] if member is not None else None)


@dataclass(frozen=True, slots=True)
class ArchiveMember:
    path: str
    directory: bool
    size: int
    hashes: tuple[tuple[str, str], ...]
    attributes: tuple
    metadata: bytes | None = field(default=None, repr=False)


@dataclass(frozen=True, slots=True)
class ArchiveReceipt:
    kind: str
    artifact_sha256: str
    members: tuple[ArchiveMember, ...]
    issues: tuple[ArchiveIssue, ...]
    metadata_root: str | None
    order: tuple[str, ...]
    container: tuple[tuple[str, str | int], ...]

    @property
    def passed(self) -> bool:
        return not self.issues


class _MemberScan:
    def __init__(self, limits: Mapping, kind: str) -> None:
        self.kind = kind
        self.expanded = 0
        self.capture_remaining = _MAX_CAPTURE
        self.expanded_limit = min(limits["max_expanded_bytes"], _MAX_EXPANDED)
        self.count_limit = min(limits["max_members"], _MAX_MEMBERS)
        self.path_budget = 2 * 1024 * 1024
        self.patterns = limits["forbidden_globs"]
        self.members: dict[str, ArchiveMember] = {}
        self.paths: dict[str, bool] = {}
        self.prefixes: dict[str, str] = {}
        self.issues: list[ArchiveIssue] = []
        self.container: tuple[tuple[str, str | int], ...] = ()

    def _allow(self, path: str, directory: bool) -> bool:
        try:
            if len(path) > _MAX_PATH:
                raise ValueError
            parts = relative_parts(path)
        except ValueError:
            self.issues.append(ArchiveIssue("unsafe_path", path[:_MAX_PATH]))
            return False
        prefix = ""
        for part in parts:
            prefix = f"{prefix}/{part}" if prefix else part
            folded_prefix = prefix.casefold()
            previous = self.prefixes.get(folded_prefix)
            if previous is None:
                self.path_budget -= len(prefix) + len(folded_prefix)
                if self.path_budget < 0:
                    raise _ArchiveError("path_budget", path)
                self.prefixes[folded_prefix] = prefix
            elif previous != prefix:
                self.issues.append(ArchiveIssue("case_collision", path))
                return False
        if path in self.paths:
            self.issues.append(ArchiveIssue("duplicate_path", path))
            return False
        self.paths[path] = directory
        folded = tuple(part.casefold() for part in parts)
        relative = "/".join(parts[1:]) if self.kind == "sdist" else path
        if _PRIVATE.intersection(folded) or any(
            part.startswith(".env.") or part.endswith((".pyc", ".pyo", ".pem", ".key")) for part in folded
        ) or any(fnmatchcase(relative, pattern) or fnmatchcase(relative, pattern.removeprefix("**/"))
                 for pattern in self.patterns):
            self.issues.append(ArchiveIssue("forbidden_path", path))
            return False
        return True

    def member(self, path: str, directory: bool, size: int, attributes: tuple, chunks: Iterable[bytes],
               *, allowed_type: bool) -> None:
        if size < 0 or size > self.expanded_limit - self.expanded:
            raise _ArchiveError("expanded_limit", path)
        self.expanded += size
        if not allowed_type or (directory and size):
            self.issues.append(ArchiveIssue("unsupported_member_type", path[:_MAX_PATH]))
            return
        if not self._allow(path, directory):
            return
        if directory:
            if any(chunks):
                raise _ArchiveError("expanded_size_mismatch", path)
            self.members[path] = ArchiveMember(path, True, 0, (), attributes)
            return
        filename = PurePosixPath(path).name
        parent = PurePosixPath(path).parent
        capture = (len(parent.parts) == 1 and
                   (filename == "PKG-INFO" if self.kind == "sdist" else
                    parent.name.endswith(".dist-info") and filename in _WHEEL_METADATA))
        if capture and size > self.capture_remaining:
            raise _ArchiveError("metadata_limit", path)
        retained = bytearray() if capture else None
        hashes = {name: hashlib.new(name) for name in _HASHES}
        actual = 0
        for chunk in chunks:
            actual += len(chunk)
            if actual > size:
                raise _ArchiveError("expanded_size_mismatch", path)
            for digest in hashes.values():
                digest.update(chunk)
            if retained is not None:
                retained.extend(chunk)
        if actual != size:
            raise _ArchiveError("expanded_size_mismatch", path)
        if retained is not None:
            self.capture_remaining -= actual
        digests = tuple((name, base64.urlsafe_b64encode(digest.digest()).rstrip(b"=").decode("ascii"))
                        for name, digest in hashes.items())
        self.members[path] = ArchiveMember(path, False, size, digests, attributes,
                                           bytes(retained) if retained is not None else None)

    def check_prefixes(self) -> None:
        for name in self.paths:
            if any(self.paths.get(str(parent)) is False for parent in PurePosixPath(name).parents):
                self.issues.append(ArchiveIssue("file_directory_collision", name))


def _zip_directory(content: bytes, limit: int) -> int:
    # APPNOTE 6.3.10 central directory and end-of-central-directory records.
    if len(content) < 22:
        raise _ArchiveError("zip_structure")
    end = content.rfind(b"PK\x05\x06", max(0, len(content) - 65557))
    if end < 0 or end > len(content) - 22:
        raise _ArchiveError("zip_structure")
    _, disk, central_disk, disk_count, count, size, start, comment = struct.unpack_from("<4s4H2IH", content, end)
    if count > limit:
        raise _ArchiveError("member_limit")
    if disk or central_disk or disk_count != count or start + size != end or end + 22 + comment != len(content):
        raise _ArchiveError("zip_structure")
    offset, actual = start, 0
    while offset < end:
        actual += 1
        if actual > limit:
            raise _ArchiveError("member_limit")
        if offset + 46 > end or content[offset:offset + 4] != b"PK\x01\x02":
            raise _ArchiveError("zip_structure")
        offset += 46 + sum(struct.unpack_from("<3H", content, offset + 28))
    if offset != end or actual != count:
        raise _ArchiveError("zip_structure")
    return start


def _zip_data(content: bytes, archive: zipfile.ZipFile, item: zipfile.ZipInfo, directory: int):
    # Opening checks the header name and overlap without extracting a member.
    with archive.open(item):
        offset = item.header_offset
        signature, _, flags, method, _, _, crc, compressed, size, name, extra = struct.unpack_from(
            "<4s5H3I2H", content, offset,
        )
        start = offset + 30 + name + extra
        end = start + item.compress_size
        if (signature != b"PK\x03\x04" or end > directory or method != item.compress_type
                or flags != item.flag_bits
                or (not flags & 8 and (crc, compressed, size) != (item.CRC, item.compress_size, item.file_size))):
            raise _ArchiveError("zip_structure", item.orig_filename)
        decoder = zlib.decompressobj(-15) if method == zipfile.ZIP_DEFLATED else None
        checksum = 0
        for position in range(start, end, _CHUNK):
            chunk = content[position:min(position + _CHUNK, end)]
            if decoder is None:
                checksum = zlib.crc32(chunk, checksum)
                yield chunk
                continue
            while chunk:
                decoded = decoder.decompress(chunk, _CHUNK)
                if decoder.unused_data:
                    raise _ArchiveError("zip_structure", item.orig_filename)
                checksum = zlib.crc32(decoded, checksum)
                yield decoded
                chunk = decoder.unconsumed_tail
        while decoder is not None and not decoder.eof and (decoded := decoder.decompress(b"", _CHUNK)):
            checksum = zlib.crc32(decoded, checksum)
            yield decoded
        if (decoder is not None and not decoder.eof) or checksum != item.CRC:
            raise _ArchiveError("zip_integrity", item.orig_filename)


def _scan_zip(content: bytes, scan: _MemberScan) -> None:
    central = _zip_directory(content, scan.count_limit)
    with zipfile.ZipFile(io.BytesIO(content)) as archive:
        scan.container = (("zip_comment", digest_bytes(archive.comment)),)
        for item in archive.infolist():
            mode = (item.external_attr >> 16) if item.create_system == 3 else 0
            directory = item.is_dir()
            allowed = (stat.S_IFMT(mode) in (0, stat.S_IFDIR if directory else stat.S_IFREG)
                       and not item.flag_bits & 1 and item.compress_type in (zipfile.ZIP_STORED, zipfile.ZIP_DEFLATED))
            attributes = (item.date_time, mode, item.flag_bits, item.compress_type, item.compress_size,
                          digest_bytes(item.extra), digest_bytes(item.comment))
            path = item.orig_filename.removesuffix("/") if directory else item.orig_filename
            scan.member(path, directory, item.file_size, attributes, _zip_data(content, archive, item, central),
                        allowed_type=allowed)


class _TarStream:
    def __init__(self, stream: gzip.GzipFile, limit: int) -> None:
        self.stream = stream
        self.remaining = limit
        self.last = b""

    def read(self, count: int) -> bytes:
        data = self.stream.read(min(count, self.remaining + 1))
        self.remaining -= len(data)
        if self.remaining < 0:
            raise _ArchiveError("expanded_limit")
        self.last = data
        return data


def _scan_tar(content: bytes, scan: _MemberScan) -> None:
    overhead = min(32 * 1024 * 1024, scan.count_limit * 2048) + _CHUNK
    with gzip.GzipFile(fileobj=io.BytesIO(content)) as compressed:
        if len(content) < 10:
            raise _ArchiveError("tar_structure")
        scan.container = (("gzip_flags", content[3]), ("gzip_mtime", int.from_bytes(content[4:8], "little")),
                          ("gzip_extra_flags", content[8]), ("gzip_os", content[9]))
        blocks = _TarStream(compressed, scan.expanded_limit + overhead)
        with tarfile.open(fileobj=blocks, mode="r|", bufsize=512) as archive:
            for index, item in enumerate(archive, 1):
                if index > scan.count_limit:
                    raise _ArchiveError("member_limit", item.name)
                allowed = (item.isdir() or item.type in (tarfile.REGTYPE, tarfile.AREGTYPE)) and not item.issparse()
                pax = digest_bytes(repr(sorted(item.pax_headers.items())).encode("utf-8", errors="surrogatepass"))
                attributes = (item.type.decode("ascii", errors="replace"), item.mode, item.mtime, item.uid, item.gid,
                              item.uname, item.gname, pax)

                def chunks(member=item):
                    if member.isdir():
                        return
                    with archive.extractfile(member) as stream:
                        yield from iter(lambda: stream.read(_CHUNK), b"")

                scan.member(item.name, item.isdir(), item.size, attributes, chunks(), allowed_type=allowed)
        if blocks.last != b"\0" * 512:
            raise _ArchiveError("tar_structure")
        trailer = 0
        while data := blocks.read(_CHUNK):
            trailer += len(data)
            if any(data):
                raise _ArchiveError("tar_trailing_data")
        if trailer < 512 or trailer % 512:
            raise _ArchiveError("tar_structure")


def _record(scan: _MemberScan, root: str) -> None:
    files = {name for name, member in scan.members.items() if not member.directory}
    path = f"{root}/RECORD"
    body = scan.members[path].metadata
    seen = set()
    try:
        assert body is not None
        for row in csv.reader(io.StringIO(body.decode("utf-8"), newline=""), strict=True):
            if len(row) != 3:
                raise _ArchiveError("record_format", path)
            name, checksum, size = row
            if name in seen or name not in files:
                scan.issues.append(ArchiveIssue("record_entry", name[:_MAX_PATH]))
                continue
            seen.add(name)
            if name == path:
                valid = not checksum and not size
            else:
                method, _, digest = checksum.partition("=")
                member = scan.members[name]
                valid = dict(member.hashes).get(method) == digest and size == str(member.size)
            if not valid:
                scan.issues.append(ArchiveIssue("record_integrity", name))
    except (UnicodeError, csv.Error) as error:
        raise _ArchiveError("record_format", path) from error
    for name in sorted(files - seen):
        scan.issues.append(ArchiveIssue("record_missing", name))


def _structure(scan: _MemberScan, filename: str, required: Iterable[str]) -> str | None:
    files = {name for name, member in scan.members.items() if not member.directory}
    roots = {path.partition("/")[0] for path in scan.paths}
    if scan.kind == "wheel":
        candidates = {name for name in roots if name.casefold().endswith(".dist-info")}
        if len(candidates) != 1:
            scan.issues.extend(ArchiveIssue("dist_info_count", name) for name in sorted(candidates) or [None])
            return None
        root = candidates.pop()
        if not root.endswith(".dist-info"):
            scan.issues.append(ArchiveIssue("dist_info_name", root))
            return None
        expected = {f"{root}/{name}" for name in ("METADATA", "WHEEL", "RECORD")}
        if expected.issubset(files):
            _record(scan, root)
        scan.issues.extend(ArchiveIssue("required_member_missing", name) for name in sorted(expected - files))
        alternatives = [(name, ()) for name in required]
    else:
        root = filename.removesuffix(".tar.gz")
        for name in sorted(roots - {root}):
            scan.issues.append(ArchiveIssue("sdist_root", name))
        expected = {f"{root}/PKG-INFO", f"{root}/pyproject.toml"}
        scan.issues.extend(ArchiveIssue("required_member_missing", name) for name in sorted(expected - files))
        alternatives = [(f"{root}/{name}", (f"{root}/src/{name}",)) for name in required]
    for name, other in alternatives:
        if name not in files and not files.intersection(other):
            scan.issues.append(ArchiveIssue("required_member_missing", name))
    return root


def inspect_archive_bytes(content: bytes, filename: str, kind: str, settings: Mapping) -> ArchiveReceipt:
    if kind not in ("wheel", "sdist"):
        raise ValueError("expected wheel or sdist")
    scan = _MemberScan(settings, kind)
    root = None
    checksum = digest_bytes(content)
    try:
        if len(content) > min(settings["max_archive_bytes"], MAX_ARTIFACT_BYTES):
            raise _ArchiveError("archive_limit")
        reader = _scan_zip if kind == "wheel" else _scan_tar
        reader(content, scan)
        scan.check_prefixes()
        root = _structure(scan, filename, settings["required_files"])
    except _ArchiveError as error:
        scan.issues.append(error.issue)
    except (EOFError, OSError, ValueError, RuntimeError, tarfile.TarError, zipfile.BadZipFile, zlib.error, struct.error):
        scan.issues.append(ArchiveIssue("invalid_archive"))
    return ArchiveReceipt(kind, checksum, tuple(scan.members[name] for name in sorted(scan.members)),
                          tuple(scan.issues), root, tuple(scan.paths), scan.container)


def inspect_archive(artifact: ArtifactFile, kind: str, settings: Mapping) -> ArchiveReceipt:
    if kind not in ("wheel", "sdist"):
        raise ValueError("expected wheel or sdist")
    limit = min(settings["max_archive_bytes"], MAX_ARTIFACT_BYTES)
    if artifact.size > limit:
        return ArchiveReceipt(kind, artifact.sha256, (), (ArchiveIssue("archive_limit"),), None, (), ())
    try:
        content = artifact.read(max_bytes=limit)
    except (OSError, RuntimeError, ValueError):
        return ArchiveReceipt(kind, artifact.sha256, (),
                              (ArchiveIssue("artifact_unreadable_or_changed"),), None, (), ())
    return inspect_archive_bytes(content, artifact.path.name, kind, settings)


def inspect_pair(build: BuildReceipt, settings: Mapping) -> tuple[ArchiveReceipt, ArchiveReceipt]:
    return inspect_archive(build.wheel, "wheel", settings), inspect_archive(build.sdist, "sdist", settings)


def archive_fact(receipts: tuple[ArchiveReceipt, ArchiveReceipt]) -> GateFact:
    content = source_json_bytes({"archives": [{
        "kind": receipt.kind, "artifact_sha256": receipt.artifact_sha256,
        "issues": [(issue.code, issue.member) for issue in receipt.issues],
        "members": [(member.path, member.directory, member.size, member.hashes) for member in receipt.members],
    } for receipt in receipts]})
    passed = all(receipt.passed for receipt in receipts)
    return GateFact(GateStatus.PASS if passed else GateStatus.FAIL, GateReason.OK if passed else GateReason.ARCHIVE_INVALID,
                    "Archive and member integrity verified." if passed else "Archive verification refused.",
                    (digest_bytes(content),))
