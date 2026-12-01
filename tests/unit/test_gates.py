from dataclasses import replace
from pathlib import Path
from random import Random

import pytest

from pkgflight.config import QualificationStage, load_policy, required_gates
from pkgflight.gates.evaluate import GateFact, GateReason, evaluate_gates, summarise
from pkgflight.gates.registry import RULES
from pkgflight.types import DecisionStatus, GateId, GateStatus


SUBJECT = "sha256:" + "1" * 64
EVIDENCE = "sha256:" + "2" * 64
PASSED = GateFact(GateStatus.PASS, GateReason.OK, "Checked", (EVIDENCE,))
CONFIG = Path(__file__).resolve().parents[1] / "fixtures/good-pure/pkgflight.toml"


@pytest.fixture
def policy():
    return load_policy(CONFIG.read_bytes().replace(b"inspection-only", b"pure-python"))


def test_registry_is_total_and_dependency_ordered():
    assert list(RULES) == list(GateId)
    for gate, rule in RULES.items():
        assert rule.revision == "1" and rule.hard_blocking
        assert all(parent < gate for parent in rule.dependencies)
    assert RULES[GateId.G11].dependencies == (GateId.G08, GateId.G09, GateId.G10)
    assert RULES[GateId.G14].dependencies == (GateId.G13,)


@pytest.mark.parametrize("stage", list(QualificationStage))
def test_evaluation_and_summary_are_order_independent(policy, stage):
    expected = required_gates(policy, stage)
    facts = dict.fromkeys(expected, PASSED)
    baseline = evaluate_gates(policy, facts, subject_sha256=SUBJECT, stage=stage)
    rng = Random(65543)
    for _ in range(10):
        order = list(expected)
        rng.shuffle(order)
        assert evaluate_gates(
            policy, {gate: PASSED for gate in order}, subject_sha256=SUBJECT, stage=stage,
        ) == baseline
        shuffled = list(baseline)
        rng.shuffle(shuffled)
        result = summarise(shuffled, policy, subject_sha256=SUBJECT, stage=stage)
        assert result.status is DecisionStatus.QUALIFIED and result.required_gates == expected


def test_missing_required_and_duplicate_cannot_qualify(policy):
    facts = dict.fromkeys(required_gates(policy, QualificationStage.SOURCE), PASSED)
    baseline = evaluate_gates(policy, facts, subject_sha256=SUBJECT)
    assert summarise(baseline[1:], policy, subject_sha256=SUBJECT).status is DecisionStatus.INCOMPLETE
    duplicate = summarise((*baseline, baseline[1]), policy, subject_sha256=SUBJECT)
    assert duplicate.status is DecisionStatus.INVALID and duplicate.reasons == ("G01:DUPLICATE_GATE",)
    missing = evaluate_gates(policy, {GateId.G00: PASSED}, subject_sha256=SUBJECT)
    assert [item.gate_id for item in missing] == list(GateId)[:5]
    assert missing[1].reason_code == GateReason.MISSING_EVIDENCE
    assert missing[4].reason_code == GateReason.BLOCKED_BY_DEPENDENCY


@pytest.mark.parametrize(("status", "reason", "expected"), [
    (GateStatus.FAIL, GateReason.CHECK_FAILED, DecisionStatus.BLOCKED),
    (GateStatus.WARN, GateReason.CHECK_WARNING, DecisionStatus.BLOCKED),
    (GateStatus.SKIP, GateReason.MISSING_EVIDENCE, DecisionStatus.INCOMPLETE),
    (GateStatus.ERROR, GateReason.EXECUTION_ERROR, DecisionStatus.INCOMPLETE),
])
def test_nonpass_required_preserves_cause_and_skips_dependents(policy, status, reason, expected):
    facts = dict.fromkeys(required_gates(policy, QualificationStage.SOURCE), PASSED)
    facts[GateId.G02] = GateFact(status, reason, "Fixture mutation")
    results = evaluate_gates(policy, facts, subject_sha256=SUBJECT)
    assert results[2].status is status and results[2].reason_code == reason
    assert results[4].status is GateStatus.SKIP and results[4].reason_code == GateReason.BLOCKED_BY_DEPENDENCY
    assert summarise(results, policy, subject_sha256=SUBJECT).status is expected


def test_optional_warning_needs_reviewed_policy(policy):
    facts = dict.fromkeys(required_gates(policy, QualificationStage.SOURCE), PASSED)
    facts[GateId.G05] = GateFact(GateStatus.WARN, GateReason.CHECK_WARNING, "Advisory")
    scope = (GateId.G05,)
    results = evaluate_gates(policy, facts, subject_sha256=SUBJECT, advisory_gates=scope)
    assert not results[-1].required
    assert summarise(
        results, policy, subject_sha256=SUBJECT, advisory_gates=scope,
    ).status is DecisionStatus.BLOCKED
    assert summarise(
        results, replace(policy, warnings_as_errors=False), subject_sha256=SUBJECT, advisory_gates=scope,
    ).status is DecisionStatus.QUALIFIED


def test_wrong_subject_revision_requirement_and_reason_are_invalid(policy):
    facts = dict.fromkeys(required_gates(policy, QualificationStage.SOURCE), PASSED)
    results = evaluate_gates(policy, facts, subject_sha256=SUBJECT)
    for changed in (
        {"subject_sha256": EVIDENCE}, {"rule_revision": "2"}, {"required": False},
        {"reason_code": "UNKNOWN"},
    ):
        altered = (replace(results[0], **changed), *results[1:])
        assert summarise(altered, policy, subject_sha256=SUBJECT).status is DecisionStatus.INVALID
    altered = (replace(results[0], evidence_sha256=()), *results[1:])
    assert summarise(altered, policy, subject_sha256=SUBJECT).status is DecisionStatus.INCOMPLETE
