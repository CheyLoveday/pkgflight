"""Exact-file staging contracts. Upload credentials belong to a protected runner."""

from collections.abc import Callable
from dataclasses import dataclass
from enum import StrEnum
import os
from pathlib import Path
from time import monotonic, sleep
from typing import Protocol

from ..evidence.canonical import EvidenceError
from ..evidence.manifest import MAX_SEALED_ARTIFACT_BYTES, digest
from ..evidence.schema import CANDIDATE, read_document
from ..evidence.verifier import _BundleReader, verify_candidate
from ..paths import _directory
from ..types import DecisionStatus, require_digest


TESTPYPI = "testpypi"
_TRANSIENT = {408, 429, 500, 502, 503, 504}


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
