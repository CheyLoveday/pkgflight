"""Exact-file staging contracts. Upload credentials belong to a protected runner."""

from collections.abc import Callable
from dataclasses import asdict, dataclass
from datetime import datetime, timezone
from enum import StrEnum
import json
import os
from pathlib import Path
from time import monotonic, sleep
from typing import Protocol
from urllib.error import HTTPError, URLError
from urllib.parse import quote, unquote, urlsplit
from urllib.request import HTTPRedirectHandler, ProxyHandler, Request, build_opener

from packaging.utils import canonicalize_name
from packaging.version import Version

from ..evidence.canonical import EvidenceError, _pairs, canonical_bytes
from ..evidence.manifest import MAX_SEALED_ARTIFACT_BYTES, digest
from ..evidence.schema import CANDIDATE, read_document
from ..evidence.verifier import _BundleReader, verify_candidate
from ..paths import _directory
from ..types import DecisionStatus, GateId, GateResultV1, GateStatus, require_digest


TESTPYPI = "testpypi"
_TRANSIENT = {408, 429, 500, 502, 503, 504}
_INDEX_HOST = "test.pypi.org"
_FILE_HOST = "test-files.pythonhosted.org"
_INDEX_JSON_LIMIT = 4 * 1024 * 1024


@dataclass(frozen=True, slots=True)
class DistributionFile:
    role: str
    filename: str
    sha256: str
    size_bytes: int


@dataclass(frozen=True, slots=True)
class IndexFile:
    filename: str
    sha256: str
    size_bytes: int
    url: str | None = None


@dataclass(frozen=True, slots=True)
class StagingCandidate:
    candidate_id: str
    manifest_sha256: str
    name: str
    version: str
    artifacts: tuple[DistributionFile, ...]


@dataclass(frozen=True, slots=True)
class StagingGrant:
    candidate_id: str
    workflow_run_id: str
    oidc_available: bool
    index: str = TESTPYPI


class RemoteError(Exception):
    def __init__(self, status: int | None) -> None:
        super().__init__("index request failed")
        self.status = status

    @property
    def transient(self) -> bool:
        return self.status is None or self.status in _TRANSIENT


class ListingTransport(Protocol):
    index: str

    def list_files(self, name: str, version: str, *, timeout: float) -> tuple[IndexFile, ...]: ...


class StagingTransport(ListingTransport, Protocol):
    def upload(self, artifact: DistributionFile, content: bytes, *, timeout: float) -> None: ...


class ReadbackTransport(ListingTransport, Protocol):
    scope: str

    def download(self, file: IndexFile, *, limit: int, timeout: float) -> bytes: ...


@dataclass(frozen=True, slots=True)
class RetryPolicy:
    attempts: int = 3
    window_seconds: int = 45
    operation_seconds: int = 10
    backoff_seconds: int = 1

    def __post_init__(self) -> None:
        if any(type(value) is not int for value in (self.attempts, self.window_seconds,
                                                     self.operation_seconds, self.backoff_seconds)):
            raise ValueError("retry limits must be integers")
        if (not 1 <= self.attempts <= 8 or not 1 <= self.window_seconds <= 300
                or not 1 <= self.operation_seconds <= self.window_seconds or not 0 <= self.backoff_seconds <= 10):
            raise ValueError("retry limits out of bounds")


class _Budget:
    def __init__(self, policy: RetryPolicy, clock: Callable[[], float], pause: Callable[[float], None]) -> None:
        self.policy = policy
        self.clock = clock
        self.pause = pause
        self.deadline = clock() + policy.window_seconds

    def timeout(self) -> float:
        remaining = self.deadline - self.clock()
        if remaining <= 0:
            raise RemoteError(None)
        return min(remaining, self.policy.operation_seconds)

    def retry(self, attempt: int) -> bool:
        if attempt == self.policy.attempts:
            return False
        delay = self.policy.backoff_seconds * (2 ** (attempt - 1))
        if self.clock() + delay >= self.deadline:
            return False
        if delay:
            self.pause(delay)
        return True


class StagingState(StrEnum):
    OBSERVED = "OBSERVED"
    STAGING_INCOMPLETE = "STAGING_INCOMPLETE"
    CONFLICT = "CONFLICT"
    FAILED = "FAILED"
    FORBIDDEN = "FORBIDDEN"


@dataclass(frozen=True, slots=True)
class StagingResult:
    candidate_id: str
    state: StagingState
    reason_code: str
    observed: tuple[IndexFile, ...] = ()
    acknowledged: tuple[str, ...] = ()
    attempts: int = 0


def candidate_files(root: Path, expected_id: str) -> tuple[StagingCandidate, dict[str, bytes]]:
    """Obtain an independently verified snapshot of the two sealed distributions."""
    require_digest(expected_id)
    verified = verify_candidate(root, expected_id=expected_id)
    if verified.status is not DecisionStatus.QUALIFIED or verified.witness is None:
        raise EvidenceError("candidate_verification_required")
    with _directory(Path(os.path.abspath(root))) as descriptor:
        reader = _BundleReader(descriptor)
        raw = reader.read("candidate.json")
        manifest = read_document(raw, CANDIDATE, require_canonical=True)
        checksum = digest(raw)
        if (manifest["candidate_id"] != expected_id or checksum != verified.witness["manifest_sha256"]):
            raise EvidenceError("staging_manifest_changed")
        subject = manifest["subject"]
        files, contents = [], {}
        for row in subject["artifacts"]:
            item = DistributionFile(row["role"], row["filename"], row["sha256"], row["size_bytes"])
            content = reader.read(row["path"], min(item.size_bytes, MAX_SEALED_ARTIFACT_BYTES))
            if len(content) != item.size_bytes or digest(content) != item.sha256:
                raise EvidenceError("staging_artifact_changed", row["path"])
            files.append(item)
            contents[item.filename] = content
    dist = subject["distribution"]
    return StagingCandidate(expected_id, checksum, dist["name"], dist["version"], tuple(files)), contents


def _matched(candidate: StagingCandidate, files: tuple[IndexFile, ...]) -> dict[str, IndexFile]:
    expected = {item.filename: item for item in candidate.artifacts}
    matched = {}
    for record in files:
        sealed = expected.get(record.filename)
        if (sealed is None or record.filename in matched or type(record.size_bytes) is not int
                or (sealed.size_bytes, sealed.sha256) != (record.size_bytes, record.sha256)):
            raise EvidenceError("remote_file_conflict")
        matched[record.filename] = record
    return matched


def stage_candidate(
    root: Path, expected_id: str, transport: StagingTransport, grant: StagingGrant | None,
    *, retry: RetryPolicy = RetryPolicy(), clock: Callable[[], float] = monotonic,
    pause: Callable[[float], None] = sleep,
) -> StagingResult:
    """Reconcile every attempt. Upload acknowledgement is never a digest witness."""
    require_digest(expected_id)
    if (grant is None or grant.index != TESTPYPI or grant.candidate_id != expected_id
            or grant.oidc_available is not True or not isinstance(grant.workflow_run_id, str)
            or not grant.workflow_run_id.strip() or transport.index != TESTPYPI):
        return StagingResult(expected_id, StagingState.FORBIDDEN, "staging_authority_missing")
    try:
        candidate, contents = candidate_files(root, expected_id)
    except (OSError, ValueError, RuntimeError):
        return StagingResult(expected_id, StagingState.FAILED, "candidate_integrity")
    budget = _Budget(retry, clock, pause)
    observed: dict[str, IndexFile] = {}
    acknowledged: set[str] = set()
    uncertain: set[str] = set()

    def result(state: StagingState, reason: str, attempt: int) -> StagingResult:
        return StagingResult(expected_id, state, reason, tuple(observed[name] for name in sorted(observed)),
                             tuple(sorted(acknowledged)), attempt)

    for attempt in range(1, retry.attempts + 1):
        try:
            observed = _matched(candidate, transport.list_files(candidate.name, candidate.version,
                                                               timeout=budget.timeout()))
        except EvidenceError:
            return result(StagingState.CONFLICT, "remote_file_conflict", attempt)
        except RemoteError as error:
            if not error.transient:
                state = StagingState.STAGING_INCOMPLETE if observed or acknowledged or uncertain else StagingState.FAILED
                return result(state, "registry_listing_failed", attempt)
        else:
            if len(observed) == len(candidate.artifacts):
                return result(StagingState.OBSERVED, "both_files_listed", attempt)
            # Reserve a later listing attempt before initiating a write.
            if attempt < retry.attempts:
                for item in candidate.artifacts:
                    if item.filename in observed or item.filename in acknowledged or item.filename in uncertain:
                        continue
                    try:
                        transport.upload(item, contents[item.filename], timeout=budget.timeout())
                    except RemoteError as error:
                        if error.status == 409:
                            return result(StagingState.CONFLICT, "upload_conflict", attempt)
                        if not error.transient:
                            state = (StagingState.STAGING_INCOMPLETE if observed or acknowledged or uncertain
                                     else StagingState.FAILED)
                            return result(state, "upload_denied", attempt)
                        if error.status != 429:
                            uncertain.add(item.filename)
                        break
                    else:
                        acknowledged.add(item.filename)
        if not budget.retry(attempt):
            break
    return result(StagingState.STAGING_INCOMPLETE,
                  "partial_or_unconfirmed" if observed or acknowledged or uncertain else "retry_exhausted", attempt)


def _url(value: str, host: str) -> str:
    try:
        parts = urlsplit(value)
        if (parts.scheme != "https" or parts.netloc != host or parts.query or parts.fragment
                or any(character.isspace() or ord(character) < 32 for character in value)):
            raise ValueError
    except (TypeError, ValueError) as error:
        raise EvidenceError("unexpected_testpypi_url") from error
    return value


def _file_url(value: str, filename: str) -> str:
    _url(value, _FILE_HOST)
    path = unquote(urlsplit(value).path)
    pieces = path.split("/")
    if (pieces[:2] != ["", "packages"] or pieces[-1] != filename or len(pieces) < 4
            or any(part in {"", ".", ".."} or "\\" in part or any(ord(char) < 32 for char in part)
                   for part in pieces[2:])):
        raise EvidenceError("unexpected_testpypi_file_path")
    return value


def parse_testpypi_listing(payload: bytes, name: str, version: str) -> tuple[IndexFile, ...]:
    """Read the version-specific Warehouse JSON metadata without following links."""
    try:
        if len(payload) > _INDEX_JSON_LIMIT:
            raise EvidenceError("registry_metadata_limit")
        document = json.loads(payload.decode("utf-8"), object_pairs_hook=_pairs)
        info = document["info"]
        if canonicalize_name(info["name"], validate=True) != name or info["version"] != version:
            raise EvidenceError("remote_release_identity")
        files = []
        for row in document["urls"]:
            filename, size = row["filename"], row["size"]
            kind = "bdist_wheel" if filename.endswith(".whl") else "sdist" if filename.endswith(".tar.gz") else None
            if (row["packagetype"] != kind or kind is None or row["yanked"] is not False
                    or type(size) is not int or not 1 <= size <= MAX_SEALED_ARTIFACT_BYTES):
                raise EvidenceError("remote_file_metadata")
            url = _file_url(row["url"], filename)
            checksum = require_digest("sha256:" + row["digests"]["sha256"])
            files.append(IndexFile(filename, checksum, size, url))
            if len(files) > 2:
                raise EvidenceError("remote_file_conflict")
        return tuple(files)
    except EvidenceError:
        raise
    except (KeyError, TypeError, ValueError, AttributeError, RecursionError) as error:
        raise EvidenceError("invalid_registry_metadata") from error


class _NoRedirects(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


class TestPyPIReader:
    """Read-only Warehouse transport. Callers must explicitly enable live access."""

    __test__ = False
    index = TESTPYPI
    scope = "live"

    def __init__(self, *, allow_live: bool) -> None:
        if allow_live is not True:
            raise EvidenceError("live_index_authority_required")
        self.opener = build_opener(ProxyHandler({}), _NoRedirects())

    def _get(self, url: str, limit: int, timeout: float) -> bytes:
        deadline = monotonic() + timeout
        request = Request(url, headers={"Accept-Encoding": "identity"}, method="GET")
        try:
            with self.opener.open(request, timeout=timeout) as response:
                content = bytearray()
                while True:
                    if monotonic() >= deadline:
                        raise RemoteError(None)
                    chunk = response.read1(min(64 * 1024, limit + 1 - len(content)))
                    if not chunk:
                        break
                    content.extend(chunk)
                    if len(content) > limit:
                        raise EvidenceError("registry_file_size_limit")
                if monotonic() > deadline:
                    raise RemoteError(None)
                return bytes(content)
        except HTTPError as error:
            error.close()
            raise RemoteError(error.code) from error
        except (URLError, TimeoutError, OSError) as error:
            raise RemoteError(None) from error

    def list_files(self, name: str, version: str, *, timeout: float) -> tuple[IndexFile, ...]:
        if canonicalize_name(name, validate=True) != name or str(Version(version)) != version:
            raise EvidenceError("remote_release_identity")
        url = f"https://{_INDEX_HOST}/pypi/{quote(name, safe='')}/{quote(version, safe='')}/json"
        return parse_testpypi_listing(self._get(_url(url, _INDEX_HOST), _INDEX_JSON_LIMIT, timeout), name, version)

    def download(self, file: IndexFile, *, limit: int, timeout: float) -> bytes:
        return self._get(_file_url(file.url, file.filename), limit, timeout)


class ReadbackState(StrEnum):
    VERIFIED = "VERIFIED"
    STAGING_INCOMPLETE = "STAGING_INCOMPLETE"
    CONFLICT = "CONFLICT"
    FAILED = "FAILED"


@dataclass(frozen=True, slots=True)
class DownloadedFile:
    role: str
    filename: str
    url: str
    listed_sha256: str
    downloaded_sha256: str
    size_bytes: int


@dataclass(frozen=True, slots=True)
class ReadbackResult:
    candidate_id: str
    state: ReadbackState
    reason_code: str
    scope: str
    manifest_sha256: str | None
    name: str | None
    version: str | None
    observed_at: str
    files: tuple[DownloadedFile, ...] = ()
    attempts: int = 0

    def to_dict(self) -> dict:
        return {"schema_version": "pkgflight-stage-readback/v1", "index": TESTPYPI,
                "candidate_id": self.candidate_id, "scope": self.scope, "state": self.state.value,
                "reason_code": self.reason_code, "manifest_sha256": self.manifest_sha256,
                "name": self.name, "version": self.version, "observed_at": self.observed_at,
                "files": [asdict(item) for item in self.files], "attempts": self.attempts}

    def gate(self) -> GateResultV1:
        status = {ReadbackState.VERIFIED: GateStatus.PASS,
                  ReadbackState.STAGING_INCOMPLETE: GateStatus.SKIP}.get(self.state, GateStatus.FAIL)
        return GateResultV1(GateId.G13, "1", self.candidate_id, status, True,
                            (digest(canonical_bytes(self.to_dict())),),
                            "OK" if status is GateStatus.PASS else self.reason_code,
                            "TestPyPI listed and served the exact sealed pair." if status is GateStatus.PASS
                            else "TestPyPI readback did not establish the exact sealed pair.")


def readback_candidate(
    root: Path, expected_id: str, transport: ReadbackTransport,
    *, retry: RetryPolicy = RetryPolicy(), clock: Callable[[], float] = monotonic,
    pause: Callable[[float], None] = sleep, observed_at: datetime | None = None,
) -> ReadbackResult:
    require_digest(expected_id)
    timestamp = observed_at if observed_at is not None else datetime.now(timezone.utc)
    if timestamp.utcoffset() is None:
        raise ValueError("readback timestamp must be timezone-aware")
    observed = timestamp.astimezone(timezone.utc).isoformat()
    scope = transport.scope
    if transport.index != TESTPYPI or scope not in {"live", "mock"}:
        raise EvidenceError("unexpected_readback_transport")
    try:
        candidate, _ = candidate_files(root, expected_id)
    except (OSError, ValueError, RuntimeError):
        return ReadbackResult(expected_id, ReadbackState.FAILED, "candidate_integrity",
                              scope, None, None, None, observed)
    budget = _Budget(retry, clock, pause)
    downloaded = []

    def result(state: ReadbackState, reason: str, attempt: int) -> ReadbackResult:
        return ReadbackResult(expected_id, state, reason, scope, candidate.manifest_sha256,
                              candidate.name, candidate.version, observed, tuple(downloaded), attempt)

    for attempt in range(1, retry.attempts + 1):
        downloaded.clear()
        try:
            listing = transport.list_files(candidate.name, candidate.version, timeout=budget.timeout())
            matching = _matched(candidate, listing)
            if len(matching) == len(candidate.artifacts):
                for artifact in candidate.artifacts:
                    remote = matching[artifact.filename]
                    url = _file_url(remote.url, remote.filename)
                    raw = transport.download(remote, limit=artifact.size_bytes, timeout=budget.timeout())
                    checksum = digest(raw)
                    downloaded.append(DownloadedFile(artifact.role, artifact.filename, url, remote.sha256,
                                                     checksum, len(raw)))
                    if len(raw) != artifact.size_bytes or checksum != artifact.sha256:
                        return result(ReadbackState.CONFLICT, "remote_raw_digest_mismatch", attempt)
                return result(ReadbackState.VERIFIED, "exact_pair_downloaded", attempt)
        except EvidenceError as error:
            return result(ReadbackState.CONFLICT, error.code, attempt)
        except RemoteError as error:
            if not error.transient and error.status != 404:
                return result(ReadbackState.FAILED, "registry_read_denied", attempt)
        if not budget.retry(attempt):
            break
    return result(ReadbackState.STAGING_INCOMPLETE, "staging_incomplete", attempt)
