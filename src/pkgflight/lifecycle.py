"""Reduce recorded observations against independently supplied authority."""

from collections.abc import Iterable, Mapping
from dataclasses import dataclass, replace
from pathlib import Path

from .evidence.canonical import canonical_bytes
from .evidence.manifest import digest
from .evidence.receipts import Authority, EventKind, LifecycleEvent, PROVIDER, read_receipts
from .evidence.verifier import VerificationResult, read_checkpoint, verify_candidate
from .types import CandidateState, DecisionStatus, StateTransitionV1, require_digest


_TARGETS = {
    EventKind.SOURCE_INSPECTED: CandidateState.INSPECTED,
    EventKind.SOURCE_QUALIFIED: CandidateState.SOURCE_QUALIFIED,
    EventKind.BUILD_COMPLETED: CandidateState.BUILT,
    EventKind.ARTIFACTS_QUALIFIED: CandidateState.ARTIFACTS_QUALIFIED,
    EventKind.CANDIDATE_SEALED: CandidateState.CANDIDATE_SEALED,
    EventKind.STAGE_OBSERVED: CandidateState.STAGED_UPLOAD_OBSERVED,
    EventKind.STAGE_VERIFIED: CandidateState.STAGED_DIGEST_VERIFIED,
    EventKind.APPROVAL_REQUESTED: CandidateState.AWAITING_HUMAN_APPROVAL,
    EventKind.PRODUCTION_OBSERVED: CandidateState.PRODUCTION_UPLOAD_OBSERVED,
    EventKind.PRODUCTION_VERIFIED: CandidateState.PRODUCTION_DIGEST_VERIFIED,
    EventKind.RECONCILED: CandidateState.RECONCILED,
}
_LOCAL_PROGRESS = frozenset({EventKind.SOURCE_INSPECTED, EventKind.SOURCE_QUALIFIED, EventKind.BUILD_COMPLETED,
                             EventKind.ARTIFACTS_QUALIFIED, EventKind.CANDIDATE_SEALED})
_PRODUCTION = frozenset({EventKind.PRODUCTION_OBSERVED, EventKind.PRODUCTION_VERIFIED, EventKind.RECONCILED})
_PUBLICATION = {
    CandidateState.PRODUCTION_UPLOAD_OBSERVED: "PRODUCTION_OBSERVED",
    CandidateState.PRODUCTION_DIGEST_VERIFIED: "PRODUCTION_VERIFIED",
    CandidateState.RECONCILED: "RECONCILED",
}


@dataclass(frozen=True, slots=True)
class TrustedEvent:
    authority: Authority
    receipt_sha256: str

    def __post_init__(self) -> None:
        object.__setattr__(self, "authority", Authority(self.authority))
        require_digest(self.receipt_sha256)


@dataclass(frozen=True, slots=True)
class LifecycleResult:
    status: DecisionStatus
    state: CandidateState
    candidate_id: str | None
    reason_code: str
    evidence_paths: tuple[str, ...]
    verification: VerificationResult | None
    checkpoint: dict | None = None

    @property
    def publication(self) -> str:
        return _PUBLICATION.get(self.state, "NOT_PUBLISHED")

    def to_dict(self) -> dict:
        return {
            "schema_version": "pkgflight-lifecycle-report/v1",
            "status": self.status.value, "state": self.state.value, "candidate_id": self.candidate_id,
            "publication": self.publication, "reason_code": self.reason_code,
            "evidence_paths": list(self.evidence_paths),
            "verification": self.verification.to_dict() if self.verification is not None else None,
            "checkpoint": self.checkpoint,
        }


def reduce_lifecycle(
    candidate_id: str, events: Iterable[LifecycleEvent], *, verification: VerificationResult | None = None,
    trusted: Mapping[str, TrustedEvent] | None = None,
) -> LifecycleResult:
    require_digest(candidate_id)
    events = tuple(events)
    provenance = {} if trusted is None else trusted
    pointers = []
    ready = (verification is not None and verification.status is DecisionStatus.QUALIFIED
             and verification.witness is not None and verification.witness.get("gate_id") == "G12"
             and verification.witness.get("schema_version") == "pkgflight-verifier-witness/v1"
             and verification.witness.get("status") == "pass"
             and verification.witness.get("candidate_id") == candidate_id
             and tuple(role for role, _ in verification.artifact_digests) == ("sdist", "wheel"))
    has_local = any(event.kind in _LOCAL_PROGRESS for event in events)
    state = CandidateState.CANDIDATE_SEALED if ready and not has_local else CandidateState.DISCOVERED

    def result(status: DecisionStatus, reason: str) -> LifecycleResult:
        return LifecycleResult(status, state, candidate_id, reason, tuple(pointers), verification)

    if verification is not None and verification.candidate_id != candidate_id:
        return result(DecisionStatus.INVALID, "verification_candidate_mismatch")
    if verification is not None and verification.status is not DecisionStatus.QUALIFIED:
        return result(verification.status, verification.reason_code)
    if ready:
        pointers.extend(("candidate.json", "receipts/seal.json"))

    unique = {}
    for event in events:
        if event.candidate_id != candidate_id:
            return result(DecisionStatus.INVALID, "wrong_event_candidate")
        prior = unique.setdefault(event.event_id, event)
        if prior != event:
            return result(DecisionStatus.INVALID, "conflicting_event_bytes")
    ordered = sorted(unique.values(), key=lambda event: event.sequence)
    sequences = [event.sequence for event in ordered]
    if len(set(sequences)) != len(sequences):
        return result(DecisionStatus.INVALID, "duplicate_event_sequence")
    if sequences != list(range(1, len(sequences) + 1)):
        return result(DecisionStatus.INCOMPLETE, "missing_event_sequence")

    approval = None
    verified_event = False
    for event in ordered:
        if event.kind is EventKind.OFFLINE_VERIFIED:
            if (not ready or state is not CandidateState.CANDIDATE_SEALED or verified_event
                    or event.evidence_sha256 != digest(canonical_bytes(verification.witness))):
                return result(DecisionStatus.INCOMPLETE, "unwitnessed_offline_verification")
            verified_event = True
            pointers.append(event.path)
            continue
        if event.kind is EventKind.APPROVAL_OBSERVED:
            if state is not CandidateState.AWAITING_HUMAN_APPROVAL or approval is not None:
                return result(DecisionStatus.BLOCKED, "out_of_order_event")
        else:
            next_state = _TARGETS[event.kind]
            try:
                StateTransitionV1(state, next_state)
            except ValueError:
                return result(DecisionStatus.BLOCKED, "out_of_order_event")
        if event.kind in PROVIDER:
            if not ready:
                return result(DecisionStatus.INCOMPLETE, "offline_verification_missing")
            witness = provenance.get(event.event_id)
            if witness is None:
                return result(DecisionStatus.INCOMPLETE, "external_authority_unverified")
            if witness.authority is not event.authority or witness.receipt_sha256 != event.sha256:
                return result(DecisionStatus.INVALID, "external_authority_mismatch")
        if event.artifact_digests and event.artifact_digests != verification.artifact_digests:
            return result(DecisionStatus.INVALID, "publication_artifact_mismatch")
        if event.kind is EventKind.APPROVAL_OBSERVED:
            approval = event.approval_reference, event.workflow_run_id
        else:
            if event.kind in _PRODUCTION and approval != (event.approval_reference, event.workflow_run_id):
                return result(DecisionStatus.BLOCKED, "approval_missing_or_mismatched")
            state = next_state
        pointers.append(event.path)
    if ready and state in {CandidateState.CANDIDATE_SEALED, CandidateState.STAGED_UPLOAD_OBSERVED,
                           CandidateState.STAGED_DIGEST_VERIFIED, CandidateState.AWAITING_HUMAN_APPROVAL,
                           *_PUBLICATION}:
        return result(DecisionStatus.QUALIFIED, "verified")
    return result(DecisionStatus.INCOMPLETE, "qualification_evidence_incomplete")


def report_candidate(root: Path, *, expected_id: str | None = None) -> LifecycleResult:
    verification = verify_candidate(root, expected_id=expected_id)
    checkpoint = read_checkpoint(root)
    if verification.status is not DecisionStatus.QUALIFIED:
        return LifecycleResult(verification.status, CandidateState.DISCOVERED, verification.candidate_id,
                               verification.reason_code, (), verification, checkpoint)
    try:
        observations = read_receipts(root)
    except (OSError, ValueError):
        return LifecycleResult(DecisionStatus.INVALID, CandidateState.CANDIDATE_SEALED, verification.candidate_id,
                               "invalid_lifecycle_receipt", ("candidate.json", "receipts/seal.json"), verification)
    return replace(reduce_lifecycle(verification.candidate_id, observations, verification=verification),
                   checkpoint=checkpoint)
