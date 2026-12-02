"""Assemble and publish the immutable candidate subject and its receipts."""

from collections.abc import Mapping
from hashlib import sha256
from pathlib import Path

from packaging.utils import parse_sdist_filename, parse_wheel_filename

from ..config import load_policy, resolved_policy_bytes
from ..gates.evaluate import GateFact
from ..gates.registry import RULES
from ..paths import publish_checkpoint_bundle, publish_new_bundle, relative_parts
from ..types import CandidateV1, GateId, GateResultV1, GateStatus, PkgFlightError
from .canonical import EvidenceError, canonical_bytes
from .checkpoint import RUN_PATH
from .schema import CANDIDATE, validate_document


PRESEAL_GATES = tuple(GateId)[:11]
CONFIG_PATH = "receipts/config.toml"
POLICY_PATH = "receipts/policy.json"
SEAL_PATH = "receipts/seal.json"
VERIFY_PATH = "receipts/verification.json"
MAX_SEALED_ARTIFACT_BYTES = 64 * 1024 * 1024
_DOMAIN = b"pkgflight:candidate:v1\n"


def digest(payload: bytes) -> str:
    return "sha256:" + sha256(payload).hexdigest()


def candidate_id(subject: dict) -> str:
    return digest(_DOMAIN + canonical_bytes(subject))


def gate_subject(subject: dict) -> str:
    return digest(canonical_bytes({key: value for key, value in subject.items() if key != "gates"}))


def receipt_path(checksum: str) -> str:
    return "receipts/" + checksum.removeprefix("sha256:") + ".json"


def seal_witness(manifest: dict) -> dict:
    return {
        "schema_version": "pkgflight-seal/v1",
        "gate_id": "G11",
        "status": "pass",
        "candidate_id": manifest["candidate_id"],
        "manifest_sha256": digest(canonical_bytes(manifest)),
    }


def verification_witness(manifest: dict) -> dict:
    return {"schema_version": "pkgflight-verifier-witness/v1", "gate_id": "G12", "status": "pass",
            "candidate_id": manifest["candidate_id"], "manifest_sha256": digest(canonical_bytes(manifest))}


def _artifact_descriptor(role: str, filename: str, content: bytes, distribution: dict) -> dict:
    try:
        if len(relative_parts(filename)) != 1 or not content:
            raise ValueError
        parser = parse_sdist_filename if role == "sdist" else parse_wheel_filename
        name, version, *_ = parser(filename)
        if (name, str(version)) != (distribution["name"], distribution["version"]):
            raise ValueError
    except ValueError as error:
        raise EvidenceError("artifact_identity", "$.subject.artifacts") from error
    return {"role": role, "path": f"artifacts/{filename}", "filename": filename,
            "sha256": digest(content), "size_bytes": len(content)}


def prepare_bundle(
    subject: dict, config_bytes: bytes, policy_bytes: bytes, artifacts: Mapping[str, tuple[str, bytes]],
    observations: Mapping[GateId, tuple[GateFact, dict]],
) -> tuple[CandidateV1, dict[str, bytes]]:
    """Validate all pre-seal inputs and return the complete bundle without filesystem effects."""
    if set(subject) != {"source", "policy", "build", "distribution"}:
        raise EvidenceError("candidate_subject", "$.subject")
    if set(artifacts) != {"sdist", "wheel"}:
        raise EvidenceError("artifact_roles", "$.subject.artifacts")
    if set(observations) != set(PRESEAL_GATES):
        raise EvidenceError("missing_or_extra_gate", "$.subject.gates")
    try:
        policy = load_policy(config_bytes)
        resolved = resolved_policy_bytes(policy)
    except PkgFlightError as error:
        raise EvidenceError("invalid_policy", "$.subject.policy") from error
    if (resolved != policy_bytes or subject["policy"] != {
        "config_sha256": digest(config_bytes), "resolved_sha256": digest(policy_bytes), "profile": "pure-python",
    } or policy.profile != "pure-python"):
        raise EvidenceError("policy_digest_mismatch", "$.subject.policy")
    distribution = subject["distribution"]
    if (distribution["name"] != policy.settings["project"]["distribution"]
            or subject["source"]["tag"] != "v" + distribution["version"]):
        raise EvidenceError("policy_or_tag_identity", "$.subject.distribution")
    files = {CONFIG_PATH: config_bytes, POLICY_PATH: policy_bytes}
    descriptors = []
    limit = min(MAX_SEALED_ARTIFACT_BYTES, policy.settings["artifacts"]["max_archive_bytes"])
    for role in ("sdist", "wheel"):
        name, data = artifacts[role]
        if len(data) > limit:
            raise EvidenceError("artifact_size_limit", "$.subject.artifacts")
        descriptor = _artifact_descriptor(role, name, data, distribution)
        descriptors.append(descriptor)
        files[descriptor["path"]] = data
    subject = subject | {"artifacts": descriptors}
    binding = gate_subject(subject)
    gates = []
    for gate in PRESEAL_GATES:
        fact, observation = observations[gate]
        if fact.status is not GateStatus.PASS or not fact.evidence_sha256 or not observation:
            raise EvidenceError("gate_not_qualified", f"$.subject.gates.{gate}")
        receipt = {
            "schema_version": "pkgflight-gate-evidence/v1",
            "gate_id": gate.value, "rule_revision": RULES[gate].revision,
            "subject_sha256": binding, "status": fact.status.value,
            "reason_code": fact.reason.value, "summary": fact.summary,
            "upstream_sha256": sorted(fact.evidence_sha256), "observation": observation,
        }
        body = canonical_bytes(receipt)
        checksum = digest(body)
        files[receipt_path(checksum)] = body
        gates.append(GateResultV1(gate, RULES[gate].revision, binding, fact.status, True,
                                  (checksum,), fact.reason.value, fact.summary).to_dict())
    subject = subject | {"gates": gates}
    candidate = CandidateV1(candidate_id(subject), subject)
    document = candidate.to_dict()
    validate_document(document, CANDIDATE)
    files[SEAL_PATH] = canonical_bytes(seal_witness(document))
    return candidate, files


def write_candidate(
    output: Path, source_root: Path, candidate: CandidateV1, files: Mapping[str, bytes],
    *, verification: dict | None = None,
) -> None:
    document = candidate.to_dict()
    validate_document(document, CANDIDATE)
    subject = document["subject"]
    if candidate_id(subject) != document["candidate_id"]:
        raise EvidenceError("candidate_id_mismatch", "$.candidate_id")
    expected = {CONFIG_PATH: subject["policy"]["config_sha256"], POLICY_PATH: subject["policy"]["resolved_sha256"],
                SEAL_PATH: digest(canonical_bytes(seal_witness(document)))}
    expected.update((item["path"], item["sha256"]) for item in subject["artifacts"])
    expected.update((receipt_path(checksum), checksum)
                    for gate in subject["gates"] for checksum in gate["evidence_sha256"])
    snapshot = dict(files)
    if set(snapshot) != set(expected):
        raise EvidenceError("unexpected_bundle_files")
    for path, checksum in expected.items():
        data = snapshot[path]
        if type(data) is not bytes or digest(data) != checksum:
            raise EvidenceError("bundle_content_mismatch", path)
    for item in subject["artifacts"]:
        if len(snapshot[item["path"]]) != item["size_bytes"]:
            raise EvidenceError("bundle_content_mismatch", item["path"])
    manifest = canonical_bytes(document)
    if verification is None:
        publish_new_bundle(output, source_root, snapshot, manifest)
        return
    if verification != verification_witness(document):
        raise EvidenceError("verification_witness_mismatch", VERIFY_PATH)
    snapshot[VERIFY_PATH] = canonical_bytes(verification)
    publish_checkpoint_bundle(output, source_root, snapshot, manifest, RUN_PATH)
