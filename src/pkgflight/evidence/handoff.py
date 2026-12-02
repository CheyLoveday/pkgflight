"""Prepare an offline-verifiable review packet for one immutable candidate."""

from collections.abc import Callable
from dataclasses import dataclass
from datetime import datetime, timezone
import io
import os
from pathlib import Path, PurePosixPath
import re
import stat
import zipfile

from ..adapters.archives import _zip_data, _zip_directory
from ..adapters.indexes import ReadbackResult, ReadbackState, RemoteError, _file_url
from ..paths import _directory, validate_paths
from ..types import DecisionStatus, require_digest
from .canonical import EvidenceError, canonical_bytes, read_json
from .checkpoint import RUN_PATH
from .manifest import CONFIG_PATH, POLICY_PATH, SEAL_PATH, VERIFY_PATH, digest, receipt_path, seal_witness
from .verifier import _BundleReader, verify_candidate


_MAX_BUNDLE_BYTES = 192 * 1024 * 1024
_MAX_BUNDLE_MEMBERS = 160
_REPOSITORY = re.compile(r"[A-Za-z0-9][A-Za-z0-9_.-]*/[A-Za-z0-9][A-Za-z0-9_.-]*")


@dataclass(frozen=True, slots=True)
class ArtifactLocator:
    repository: str
    workflow_run_id: int
    artifact_id: int
    archive_sha256: str
    expires_at: datetime

    def __post_init__(self) -> None:
        if not isinstance(self.repository, str) or not _REPOSITORY.fullmatch(self.repository):
            raise EvidenceError("invalid_artifact_repository")
        if any(type(item) is not int or item < 1 for item in (self.workflow_run_id, self.artifact_id)):
            raise EvidenceError("invalid_artifact_id")
        require_digest(self.archive_sha256)
        _utc(self.expires_at)

    def to_dict(self) -> dict:
        return {
            "repository": self.repository, "workflow_run_id": self.workflow_run_id, "artifact_id": self.artifact_id,
            "archive_sha256": self.archive_sha256, "expires_at": _utc(self.expires_at).isoformat(),
            "download_endpoint": f"https://api.github.com/repos/{self.repository}/actions/artifacts/{self.artifact_id}/zip",
        }


def _utc(time: datetime) -> datetime:
    if not isinstance(time, datetime) or time.utcoffset() is None:
        raise EvidenceError("handoff_requires_timezone")
    return time.astimezone(timezone.utc)


def _match_stage(stage: ReadbackResult, subject: dict, expected_id: str, checksum: str) -> bool:
    dist = subject["distribution"]
    if (stage.state is not ReadbackState.VERIFIED or stage.scope not in {"mock", "live"}
            or stage.candidate_id != expected_id or stage.manifest_sha256 != checksum
            or (stage.name, stage.version) != (dist["name"], dist["version"])):
        return False
    measured = [(item.role, item.filename, item.listed_sha256, item.downloaded_sha256, item.size_bytes)
                for item in stage.files]
    expected = [(item["role"], item["filename"], item["sha256"], item["sha256"], item["size_bytes"])
                for item in subject["artifacts"]]
    return measured == expected and all(_file_url(item.url, item.filename) for item in stage.files)


def _prove_fetch(reader: _BundleReader, data: bytes, locator: ArtifactLocator, mandatory: set[str]) -> None:
    if type(data) is not bytes or not 0 < len(data) <= _MAX_BUNDLE_BYTES or digest(data) != locator.archive_sha256:
        raise EvidenceError("custody_archive_digest")
    central = _zip_directory(data, _MAX_BUNDLE_MEMBERS)
    optional = {RUN_PATH, VERIFY_PATH}
    files = set()
    member_paths = []
    total = 0
    with zipfile.ZipFile(io.BytesIO(data)) as archive:
        for member in archive.infolist():
            directory = member.is_dir()
            name = member.orig_filename.removesuffix("/") if directory else member.orig_filename
            member_paths.append(name)
            mode = member.external_attr >> 16
            expected_mode = stat.S_IFDIR if directory else stat.S_IFREG
            if (member.flag_bits & 1 or member.compress_type not in {zipfile.ZIP_STORED, zipfile.ZIP_DEFLATED}
                    or (member.create_system == 3 and stat.S_IFMT(mode) not in {0, expected_mode})):
                raise EvidenceError("unsafe_custody_archive")
            if directory:
                if (name not in {"artifacts", "receipts"} or member.file_size
                        or any(_zip_data(data, archive, member, central))):
                    raise EvidenceError("unexpected_custody_member")
                continue
            if name not in mandatory | optional:
                raise EvidenceError("unexpected_custody_member")
            total += member.file_size
            if total > _MAX_BUNDLE_BYTES:
                raise EvidenceError("custody_archive_size")
            expected = reader.read(name, member.file_size)
            if len(expected) != member.file_size:
                raise EvidenceError("custody_member_length")
            offset = 0
            for piece in _zip_data(data, archive, member, central):
                if piece != expected[offset:offset + len(piece)]:
                    raise EvidenceError("custody_member_digest")
                offset += len(piece)
            if offset != len(expected):
                raise EvidenceError("custody_member_length")
            files.add(name)
    validate_paths(member_paths)
    if not mandatory.issubset(files):
        raise EvidenceError("incomplete_custody_archive")


def make_handoff(
    root: Path, expected_id: str, *, stage: ReadbackResult | None, locator: ArtifactLocator | None,
    fetch_archive: Callable[[ArtifactLocator, int], bytes] | None, checked_at: datetime, review_until: datetime,
) -> dict:
    require_digest(expected_id)
    now, review = _utc(checked_at), _utc(review_until)
    if review < now:
        raise EvidenceError("handoff_review_deadline_elapsed")
    verification = verify_candidate(root, expected_id=expected_id)
    document = {
        "schema_version": "pkgflight-release-handoff/v1",
        "candidate_id": expected_id,
        "state": "INCOMPLETE",
        "checked_at": now.isoformat(),
        "review_until": review.isoformat(),
        "verification": verification.to_dict(),
        "manifest_sha256": None,
        "source": None,
        "policy": None,
        "distribution": None,
        "artifacts": [],
        "gates": [],
        "stage_readback": None,
        "custody": locator.to_dict() if locator is not None else None,
        "missing_evidence": [],
        "human_decision": {"decision": None, "reviewer": None, "approval_reference": None},
    }
    missing = document["missing_evidence"]
    if verification.status is not DecisionStatus.QUALIFIED or verification.witness is None:
        missing.append("offline_verification")
        return document
    try:
        with _directory(Path(os.path.abspath(root))) as descriptor:
            reader = _BundleReader(descriptor)
            data = reader.read("candidate.json")
            checksum = digest(data)
            if checksum != verification.witness["manifest_sha256"]:
                raise EvidenceError("handoff_manifest_changed")
            manifest = read_json(data, require_canonical=True)
            subject = manifest["subject"]
            document["manifest_sha256"] = checksum
            for key in ("source", "policy", "distribution", "artifacts"):
                document[key] = subject[key]
            document["gates"] = [
                *subject["gates"], {"gate_id": "G11", "status": "pass",
                                    "witness_sha256": digest(canonical_bytes(seal_witness(manifest)))},
                {"gate_id": "G12", "status": "pass", "witness_sha256": digest(canonical_bytes(verification.witness))},
            ]
            try:
                stage_matches = stage is not None and _match_stage(stage, subject, expected_id, checksum)
            except (ValueError, TypeError):
                stage_matches = False
            if not stage_matches:
                missing.append("exact_stage_readback")
            elif not now >= _utc(datetime.fromisoformat(stage.observed_at)):
                missing.append("stage_observation_time")
            else:
                document["stage_readback"] = stage.to_dict()
                document["gates"].append(stage.gate().to_dict())
            if locator is None or fetch_archive is None:
                missing.append("reproducible_custody_fetch")
            elif _utc(locator.expires_at) <= review:
                missing.append("artifact_retention")
            if missing:
                return document
            mandatory = {"candidate.json", CONFIG_PATH, POLICY_PATH, SEAL_PATH,
                         *(item["path"] for item in subject["artifacts"])}
            mandatory.update(receipt_path(checksum) for gate in subject["gates"] for checksum in gate["evidence_sha256"])
            _prove_fetch(reader, fetch_archive(locator, _MAX_BUNDLE_BYTES), locator, mandatory)
    except (ValueError, TypeError, OSError, RemoteError, zipfile.BadZipFile, RuntimeError):
        missing.append("immutable_artifact_fetch_verification")
        return document
    document["state"] = "AWAITING_HUMAN_APPROVAL" if stage.scope == "live" else "MOCK_REVIEW_READY"
    return document
