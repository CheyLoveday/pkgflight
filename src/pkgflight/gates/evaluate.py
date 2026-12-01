"""Evaluate and independently summarise gate observations without side effects."""

from collections.abc import Iterable, Mapping
from dataclasses import dataclass
from enum import StrEnum

from ..config import QualificationStage, required_gates
from ..types import (
    DecisionStatus, GateId, GateResultV1, GateStatus, PolicyV1, QualificationDecisionV1, require_digest,
)
from .registry import RULES


class GateReason(StrEnum):
    OK = "OK"
    MISSING_EVIDENCE = "MISSING_EVIDENCE"
    BLOCKED_BY_DEPENDENCY = "BLOCKED_BY_DEPENDENCY"
    CHECK_FAILED = "CHECK_FAILED"
    CHECK_WARNING = "CHECK_WARNING"
    EXECUTION_ERROR = "EXECUTION_ERROR"
    SOURCE_UNRESOLVED = "SOURCE_UNRESOLVED"
    SOURCE_DETACHED = "SOURCE_DETACHED"
    SOURCE_DIRTY = "SOURCE_DIRTY"
    UNTRACKED_INPUTS = "UNTRACKED_INPUTS"
    TAG_MOVED = "TAG_MOVED"
    METADATA_UNRESOLVED = "METADATA_UNRESOLVED"
    DISTRIBUTION_MISMATCH = "DISTRIBUTION_MISMATCH"
    RAW_DISTRIBUTION_MISMATCH = "RAW_DISTRIBUTION_MISMATCH"
    RAW_VERSION_MISMATCH = "RAW_VERSION_MISMATCH"
    VERSION_TAG_MISMATCH = "VERSION_TAG_MISMATCH"
    UNSUPPORTED_PYTHON = "UNSUPPORTED_PYTHON"
    UNSAFE_SOURCE_PATH = "UNSAFE_SOURCE_PATH"
    COMMAND_NOT_APPROVED = "COMMAND_NOT_APPROVED"
    EXECUTABLE_UNAVAILABLE = "EXECUTABLE_UNAVAILABLE"
    COMMAND_TIMEOUT = "COMMAND_TIMEOUT"
    COMMAND_SIGNAL = "COMMAND_SIGNAL"
    OUTPUT_LIMIT = "OUTPUT_LIMIT"
    UNSUPPORTED_BACKEND = "UNSUPPORTED_BACKEND"
    UNSUPPORTED_LAYOUT = "UNSUPPORTED_LAYOUT"
    BINARY_EXTENSION_UNSUPPORTED = "BINARY_EXTENSION_UNSUPPORTED"
    COMMAND_NOT_RUN = "COMMAND_NOT_RUN"
    NO_REQUIRED_COMMANDS = "NO_REQUIRED_COMMANDS"
    ARCHIVE_INVALID = "ARCHIVE_INVALID"
    BUILT_IDENTITY_MISMATCH = "BUILT_IDENTITY_MISMATCH"
    ARTIFACT_METADATA_INVALID = "ARTIFACT_METADATA_INVALID"
    INSTALLED_ARTIFACT_FAILED = "INSTALLED_ARTIFACT_FAILED"
    INSTALL_MATRIX_INCOMPLETE = "INSTALL_MATRIX_INCOMPLETE"


_REASONS = frozenset(GateReason)


@dataclass(frozen=True, slots=True)
class GateFact:
    status: GateStatus
    reason: GateReason
    summary: str
    evidence_sha256: tuple[str, ...] = ()

    def __post_init__(self) -> None:
        object.__setattr__(self, "status", GateStatus(self.status))
        object.__setattr__(self, "reason", GateReason(self.reason))
        digests = tuple(require_digest(value) for value in self.evidence_sha256)
        if len(set(digests)) != len(digests):
            raise ValueError("duplicate evidence digest")
        if (self.reason is GateReason.OK) != (self.status is GateStatus.PASS):
            raise ValueError("the OK reason is reserved for a passing observation")
        object.__setattr__(self, "evidence_sha256", digests)


def _scope(
    policy: PolicyV1, stage: QualificationStage, advisory_gates: tuple[GateId, ...],
) -> tuple[tuple[GateId, ...], tuple[GateId, ...]]:
    mandatory = required_gates(policy, stage)
    advisory = tuple(GateId(gate) for gate in advisory_gates)
    if len(set(advisory)) != len(advisory) or set(mandatory).intersection(advisory):
        raise ValueError("advisory gates cannot duplicate each other or the phase minima")
    return mandatory, tuple(sorted((*mandatory, *advisory)))


def evaluate_gates(
    policy: PolicyV1, facts: Mapping[GateId, GateFact], *, subject_sha256: str,
    stage: QualificationStage = QualificationStage.SOURCE, advisory_gates: tuple[GateId, ...] = (),
) -> tuple[GateResultV1, ...]:
    require_digest(subject_sha256)
    mandatory, scope = _scope(policy, stage, advisory_gates)
    if not set(facts).issubset(scope) or not all(isinstance(fact, GateFact) for fact in facts.values()):
        raise ValueError("unexpected gate observation")
    results: dict[GateId, GateResultV1] = {}
    for gate in scope:
        rule = RULES[gate]
        blocked = [
            item for item in rule.dependencies
            if item not in results or results[item].status is not GateStatus.PASS
        ]
        fact = facts.get(gate)
        if blocked:
            fact = GateFact(GateStatus.SKIP, GateReason.BLOCKED_BY_DEPENDENCY,
                            "Required dependencies: " + ", ".join(blocked))
        elif fact is None or (fact.status is GateStatus.PASS and not fact.evidence_sha256):
            fact = GateFact(GateStatus.SKIP, GateReason.MISSING_EVIDENCE, "No bound observation.")
        results[gate] = GateResultV1(
            gate, rule.revision, subject_sha256, fact.status, gate in mandatory,
            tuple(sorted(fact.evidence_sha256)), fact.reason.value, fact.summary,
        )
    return tuple(results.values())


def summarise(
    results: Iterable[GateResultV1], policy: PolicyV1, *, subject_sha256: str,
    stage: QualificationStage = QualificationStage.SOURCE, advisory_gates: tuple[GateId, ...] = (),
) -> QualificationDecisionV1:
    require_digest(subject_sha256)
    mandatory, scope = _scope(policy, stage, advisory_gates)
    by_gate: dict[GateId, GateResultV1] = {}
    invalid: set[str] = set()
    for result in results:
        if not isinstance(result, GateResultV1):
            invalid.add("INVALID_GATE_RECORD")
            continue
        gate = result.gate_id
        if gate not in scope:
            invalid.add(f"{gate}:UNEXPECTED_GATE")
            continue
        if gate in by_gate:
            invalid.add(f"{gate}:DUPLICATE_GATE")
        by_gate[gate] = result
        if result.subject_sha256 != subject_sha256 or result.rule_revision != RULES[gate].revision:
            invalid.add(f"{gate}:WRONG_GATE_BINDING")
        if result.required != (gate in mandatory):
            invalid.add(f"{gate}:WRONG_GATE_REQUIREMENT")
        if result.reason_code not in _REASONS or (
            (result.reason_code == GateReason.OK) != (result.status is GateStatus.PASS)
        ):
            invalid.add(f"{gate}:INVALID_REASON")
    if invalid:
        return QualificationDecisionV1(DecisionStatus.INVALID, mandatory, tuple(sorted(invalid)))

    failures = []
    incomplete = []
    for gate in scope:
        result = by_gate.get(gate)
        if result is None:
            incomplete.append(f"{gate}:{GateReason.MISSING_EVIDENCE}")
        elif result.status is GateStatus.PASS:
            if not result.evidence_sha256:
                incomplete.append(f"{gate}:{GateReason.MISSING_EVIDENCE}")
            elif any(
                parent not in scope or (parent in by_gate and by_gate[parent].status is not GateStatus.PASS)
                for parent in RULES[gate].dependencies
            ):
                invalid.add(f"{gate}:UNSATISFIED_DEPENDENCIES")
        elif result.status is GateStatus.WARN and gate not in mandatory and not policy.warnings_as_errors:
            continue
        elif result.status in {GateStatus.FAIL, GateStatus.WARN}:
            failures.append(f"{gate}:{result.reason_code}")
        else:
            incomplete.append(f"{gate}:{result.reason_code}")
    if invalid:
        return QualificationDecisionV1(DecisionStatus.INVALID, mandatory, tuple(sorted(invalid)))
    if failures:
        return QualificationDecisionV1(DecisionStatus.BLOCKED, mandatory, tuple(failures + incomplete))
    if incomplete:
        return QualificationDecisionV1(DecisionStatus.INCOMPLETE, mandatory, tuple(incomplete))
    return QualificationDecisionV1(DecisionStatus.QUALIFIED, mandatory)
