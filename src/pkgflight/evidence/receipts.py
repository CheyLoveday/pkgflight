"""Store immutable lifecycle observations outside the sealed candidate subject."""

from dataclasses import dataclass
from enum import StrEnum
import os
from pathlib import Path
import re
from uuid import uuid4

from ..paths import _directory
from ..types import require_digest
from .canonical import EvidenceError, canonical_bytes, read_json
from .manifest import digest
from .schema import CANDIDATE, read_document
from .verifier import EVENT_DIRECTORY, _BundleReader


EVENT_SCHEMA = "pkgflight-lifecycle-event/v1"
_EVENT_ID = re.compile(r"[A-Za-z0-9][A-Za-z0-9_-]{0,95}")
_TEMP_FILE = re.compile(r"\.pkgflight-[0-9a-f]{32}\.tmp")


class EventKind(StrEnum):
    SOURCE_INSPECTED = "source_inspected"
    SOURCE_QUALIFIED = "source_qualified"
    BUILD_COMPLETED = "build_completed"
    ARTIFACTS_QUALIFIED = "artifacts_qualified"
    CANDIDATE_SEALED = "candidate_sealed"
    OFFLINE_VERIFIED = "offline_verified"
    STAGE_OBSERVED = "stage_observed"
    STAGE_VERIFIED = "stage_verified"
    APPROVAL_REQUESTED = "approval_requested"
    APPROVAL_OBSERVED = "approval_observed"
    PRODUCTION_OBSERVED = "production_observed"
    PRODUCTION_VERIFIED = "production_verified"
    RECONCILED = "reconciled"


class Authority(StrEnum):
    LOCAL = "local"
    TESTPYPI = "testpypi"
    GITHUB = "github"
    PYPI = "pypi"


PROVIDER = {
    EventKind.STAGE_OBSERVED: Authority.TESTPYPI,
    EventKind.STAGE_VERIFIED: Authority.TESTPYPI,
    EventKind.APPROVAL_OBSERVED: Authority.GITHUB,
    EventKind.PRODUCTION_OBSERVED: Authority.PYPI,
    EventKind.PRODUCTION_VERIFIED: Authority.PYPI,
    EventKind.RECONCILED: Authority.PYPI,
}
_ARTIFACT_EVENTS = frozenset(PROVIDER) - {EventKind.APPROVAL_OBSERVED}
_APPROVAL_EVENTS = frozenset({EventKind.APPROVAL_OBSERVED, EventKind.PRODUCTION_OBSERVED,
                             EventKind.PRODUCTION_VERIFIED, EventKind.RECONCILED})


@dataclass(frozen=True, slots=True)
class LifecycleEvent:
    candidate_id: str
    event_id: str
    sequence: int
    kind: EventKind
    authority: Authority
    evidence_sha256: str
    artifact_digests: tuple[tuple[str, str], ...] = ()
    approval_reference: str | None = None
    workflow_run_id: str | None = None

    def __post_init__(self) -> None:
        require_digest(self.candidate_id)
        require_digest(self.evidence_sha256)
        if not isinstance(self.event_id, str) or _EVENT_ID.fullmatch(self.event_id) is None:
            raise EvidenceError("invalid_event_id")
        if type(self.sequence) is not int or not 1 <= self.sequence <= 2 ** 31 - 1:
            raise EvidenceError("invalid_event_sequence")
        object.__setattr__(self, "kind", EventKind(self.kind))
        object.__setattr__(self, "authority", Authority(self.authority))
        if self.authority is not PROVIDER.get(self.kind, Authority.LOCAL):
            raise EvidenceError("event_authority_mismatch")
        if self.kind in _ARTIFACT_EVENTS:
            if tuple(key for key, _ in self.artifact_digests) != ("sdist", "wheel"):
                raise EvidenceError("event_artifact_roles")
            for _, checksum in self.artifact_digests:
                require_digest(checksum)
        elif self.artifact_digests != ():
            raise EvidenceError("unexpected_event_artifacts")
        references = self.approval_reference, self.workflow_run_id
        if self.kind in _APPROVAL_EVENTS:
            if not all(isinstance(value, str) and 0 < len(value) <= 200
                       and not any(char.isspace() for char in value) for value in references):
                raise EvidenceError("invalid_approval_reference")
        elif references != (None, None):
            raise EvidenceError("unexpected_approval_reference")

    def to_dict(self) -> dict:
        return {
            "schema_version": EVENT_SCHEMA, "candidate_id": self.candidate_id, "event_id": self.event_id,
            "sequence": self.sequence, "kind": self.kind.value, "authority": self.authority.value,
            "evidence_sha256": self.evidence_sha256, "artifact_sha256": dict(self.artifact_digests),
            "approval_reference": self.approval_reference, "workflow_run_id": self.workflow_run_id,
        }

    @classmethod
    def from_bytes(cls, payload: bytes) -> "LifecycleEvent":
        document = read_json(payload, require_canonical=True)
        try:
            if document.pop("schema_version") != EVENT_SCHEMA:
                raise EvidenceError("unsupported_lifecycle_schema")
            artifacts = document.pop("artifact_sha256")
            if not isinstance(artifacts, dict):
                raise ValueError
            return cls(artifact_digests=tuple(sorted(artifacts.items())), **document)
        except EvidenceError:
            raise
        except (KeyError, TypeError, ValueError) as error:
            raise EvidenceError("invalid_lifecycle_receipt") from error

    @property
    def sha256(self) -> str:
        return digest(canonical_bytes(self.to_dict()))

    @property
    def filename(self) -> str:
        return f"{self.candidate_id.removeprefix('sha256:')}--{self.event_id}.json"

    @property
    def path(self) -> str:
        return f"{EVENT_DIRECTORY}/{self.filename}"


def append_receipt(root: Path, event: LifecycleEvent) -> bool:
    """Return True for the first write and False for a byte-identical retry."""
    body = canonical_bytes(event.to_dict())
    with _directory(Path(os.path.abspath(root))) as descriptor:
        reader = _BundleReader(descriptor)
        manifest = read_document(reader.read("candidate.json"), CANDIDATE, require_canonical=True)
        if manifest["candidate_id"] != event.candidate_id:
            raise EvidenceError("wrong_event_candidate")
        with reader._open_dir(("receipts",)) as receipts:
            try:
                os.mkdir("events", 0o700, dir_fd=receipts)
            except FileExistsError:
                pass
        with reader._open_dir(("receipts", "events")) as directory:
            temporary = f".pkgflight-{uuid4().hex}.tmp"
            fd = os.open(temporary, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600, dir_fd=directory)
            try:
                with os.fdopen(fd, "wb") as stream:
                    stream.write(body)
                    stream.flush()
                    os.fsync(stream.fileno())
                try:
                    os.link(temporary, event.filename, src_dir_fd=directory, dst_dir_fd=directory,
                            follow_symlinks=False)
                except FileExistsError:
                    if reader.read(event.path) == body:
                        return False
                    raise EvidenceError("conflicting_event_bytes", event.path)
            finally:
                os.unlink(temporary, dir_fd=directory)
    return True


def read_receipts(root: Path) -> tuple[LifecycleEvent, ...]:
    with _directory(Path(os.path.abspath(root))) as descriptor:
        reader = _BundleReader(descriptor)
        observations = []
        prefix = EVENT_DIRECTORY + "/"
        for path in sorted(reader.inventory()):
            if not path.startswith(prefix) or _TEMP_FILE.fullmatch(path.removeprefix(prefix)):
                continue
            event = LifecycleEvent.from_bytes(reader.read(path))
            if path != event.path:
                raise EvidenceError("lifecycle_filename_mismatch")
            observations.append(event)
    return tuple(observations)
