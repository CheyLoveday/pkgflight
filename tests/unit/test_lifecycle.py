from dataclasses import replace

import pytest

from pkgflight.evidence.canonical import EvidenceError, canonical_bytes
from pkgflight.evidence.manifest import digest, prepare_bundle, write_candidate
from pkgflight.evidence.receipts import Authority, EventKind, LifecycleEvent, PROVIDER, append_receipt, read_receipts
from pkgflight.evidence.verifier import VerificationResult
from pkgflight.lifecycle import TrustedEvent, reduce_lifecycle
from pkgflight.types import CandidateState, DecisionStatus

from test_manifest_hashes import inputs


PAIR = (("sdist", digest(b"sdist")), ("wheel", digest(b"wheel")))
ID = digest(b"verified fixture")
WITNESS = {"schema_version": "pkgflight-verifier-witness/v1", "gate_id": "G12", "status": "pass",
           "candidate_id": ID, "manifest_sha256": digest(b"fixture manifest")}
VERIFIED = VerificationResult(DecisionStatus.QUALIFIED, ID, "verified", witness=WITNESS, artifact_digests=PAIR)


def event(kind, sequence, *, candidate_id=ID, evidence=None):
    registry = {EventKind.STAGE_OBSERVED, EventKind.STAGE_VERIFIED, EventKind.PRODUCTION_OBSERVED,
                EventKind.PRODUCTION_VERIFIED, EventKind.RECONCILED}
    approval = kind in {EventKind.APPROVAL_OBSERVED, EventKind.PRODUCTION_OBSERVED,
                        EventKind.PRODUCTION_VERIFIED, EventKind.RECONCILED}
    return LifecycleEvent(
        candidate_id, f"event-{sequence}", sequence, kind, PROVIDER.get(kind, Authority.LOCAL),
        digest(b"synthetic evidence") if evidence is None else evidence, PAIR if kind in registry else (),
        "approval-1" if approval else None, "run-1" if approval else None,
    )


def sequence():
    return tuple(event(kind, n, evidence=digest(canonical_bytes(WITNESS)) if kind is EventKind.OFFLINE_VERIFIED else None)
                 for n, kind in enumerate(EventKind, 1))


def test_legal_lifecycle_is_deterministic_and_sealed_candidate_is_not_published():
    local = reduce_lifecycle(ID, (), verification=VERIFIED)
    assert local.status is DecisionStatus.QUALIFIED
    assert local.state is CandidateState.CANDIDATE_SEALED and local.publication == "NOT_PUBLISHED"
    events = sequence()
    trust = {item.event_id: TrustedEvent(item.authority, item.sha256) for item in events if item.kind in PROVIDER}
    result = reduce_lifecycle(ID, events, verification=VERIFIED, trusted=trust)
    assert result.state is CandidateState.RECONCILED and result.publication == "RECONCILED"
    assert result.status is DecisionStatus.QUALIFIED
    assert reduce_lifecycle(ID, reversed((*events, events[0])), verification=VERIFIED, trusted=trust) == result
    assert len(result.evidence_paths) == len(events) + 2


def test_out_of_order_wrong_candidate_and_forged_approval_do_not_advance():
    early = event(EventKind.PRODUCTION_OBSERVED, 1)
    early_result = reduce_lifecycle(ID, [early], verification=VERIFIED,
                                    trusted={early.event_id: TrustedEvent(early.authority, early.sha256)})
    assert early_result.status is DecisionStatus.BLOCKED and early_result.publication == "NOT_PUBLISHED"
    wrong = reduce_lifecycle(ID, [event(EventKind.SOURCE_INSPECTED, 1, candidate_id=digest(b"other"))],
                             verification=VERIFIED)
    assert wrong.reason_code == "wrong_event_candidate" and wrong.publication == "NOT_PUBLISHED"
    events = sequence()
    approved = next(item for item in events if item.kind is EventKind.APPROVAL_OBSERVED)
    forged = replace(approved, workflow_run_id="different-run")
    trust = {item.event_id: TrustedEvent(item.authority, item.sha256) for item in events if item.kind in PROVIDER}
    changed = tuple(forged if item is approved else item for item in events)
    result = reduce_lifecycle(ID, changed, verification=VERIFIED, trusted=trust)
    assert result.status is DecisionStatus.INVALID and result.reason_code == "external_authority_mismatch"
    assert result.state is CandidateState.AWAITING_HUMAN_APPROVAL and result.publication == "NOT_PUBLISHED"
    unverified = reduce_lifecycle(ID, events, verification=VERIFIED)
    assert unverified.status is DecisionStatus.INCOMPLETE and unverified.publication == "NOT_PUBLISHED"
    published = next(item for item in events if item.kind is EventKind.PRODUCTION_OBSERVED)
    other_artifact = replace(published, artifact_digests=(PAIR[0], ("wheel", digest(b"wrong bytes"))))
    trust[published.event_id] = TrustedEvent(Authority.PYPI, other_artifact.sha256)
    altered = tuple(other_artifact if item is published else item for item in events)
    result = reduce_lifecycle(ID, altered, verification=VERIFIED, trusted=trust)
    assert result.reason_code == "publication_artifact_mismatch" and result.publication == "NOT_PUBLISHED"


def test_append_only_retry_conflict_and_candidate_binding(tmp_path):
    manifest, files = prepare_bundle(*inputs())
    source = tmp_path / "source"
    source.mkdir()
    output = tmp_path / "candidate"
    write_candidate(output, source, manifest, files)
    raw = (output / "candidate.json").read_bytes()
    item = event(EventKind.SOURCE_INSPECTED, 1, candidate_id=manifest.candidate_id)
    assert append_receipt(output, item)
    assert not append_receipt(output, item)
    assert read_receipts(output) == (item,)
    assert LifecycleEvent.from_bytes((output / item.path).read_bytes()) == item
    with pytest.raises(EvidenceError, match="conflicting_event_bytes"):
        append_receipt(output, replace(item, evidence_sha256=digest(b"other evidence")))
    with pytest.raises(EvidenceError, match="wrong_event_candidate"):
        append_receipt(output, replace(item, candidate_id=ID))
    assert read_receipts(output) == (item,)
    assert all((output / name).read_bytes() == body for name, body in files.items())
    assert (output / "candidate.json").read_bytes() == raw
