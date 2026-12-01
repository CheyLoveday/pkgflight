"""Plan reviewed source checks, then execute only the approved Git snapshot."""

from dataclasses import dataclass
from pathlib import Path
from tempfile import TemporaryDirectory

from .adapters.git import copy_committed_source
from .adapters.runner import CommandObservation, has_sensitive_arguments, run_check
from .config import LoadedPolicyV1, QualificationStage, load_repository_policy
from .gates.evaluate import GateReason, evaluate_gates, summarise
from .gates.profiles import ProfilePlan, assess_commands, plan_profile
from .gates.source import SourceAssessment, assess_source, digest_bytes
from .inventory import inspect_project
from .paths import UnsafePathError, read_bytes
from .reports import check_document, json_text, recheck_report
from .types import (
    DecisionStatus, ErrorCode, GateId, GateStatus, InventoryV1, PkgFlightError, PolicyProfile,
    QualificationDecisionV1, require_digest,
)


MAX_PLAN_BYTES = 4 * 1024 * 1024


@dataclass(frozen=True, slots=True)
class CheckContext:
    root: Path
    inventory: InventoryV1
    config: LoadedPolicyV1
    profile: ProfilePlan
    source: SourceAssessment


@dataclass(frozen=True, slots=True)
class ApprovedPlan:
    context: CheckContext
    content: bytes


def from_static(root: Path, inventory: InventoryV1, policy: LoadedPolicyV1) -> CheckContext:
    profile = plan_profile(policy.policy, inventory)
    source = assess_source(inventory, policy, profile.block_reason)
    return CheckContext(root, inventory, policy, profile, source)


def _context(root: Path) -> CheckContext:
    try:
        root = root.resolve(strict=True)
    except (OSError, RuntimeError, ValueError) as error:
        raise PkgFlightError(ErrorCode.SOURCE_UNRESOLVED, "Project root cannot be resolved.") from error
    return from_static(root, inspect_project(root), load_repository_policy(root))


def _preflight(context: CheckContext) -> QualificationDecisionV1:
    facts = context.source.facts()
    policy = context.config.policy
    binding = context.source.subject_sha256
    phase = QualificationStage.INSPECTION
    gates = evaluate_gates(policy, facts, subject_sha256=binding, stage=phase)
    return summarise(gates, policy, subject_sha256=binding, stage=phase)


def plan_document(context: CheckContext) -> dict:
    decision = _preflight(context)
    commands = context.profile.commands if context.profile.stage is QualificationStage.SOURCE else ()
    if any(has_sensitive_arguments(command) for command in commands):
        raise PkgFlightError(ErrorCode.CONFIG_INVALID, "Check argv contains a credential. Use credential-free checks.")
    return {
        "schema_version": "pkgflight-check-plan/v1",
        "profile": context.config.policy.profile.value,
        "subject_sha256": context.source.subject_sha256,
        "source_commit": context.inventory.commit,
        "config_sha256": context.config.raw_sha256,
        "resolved_policy_sha256": context.config.resolved_sha256,
        "preflight": decision.to_dict(),
        "commands": [
            {"id": command.command_id, "argv": list(command.argv), "argv_sha256": command.argv_sha256,
             "required": command.required, "timeout_seconds": command.timeout_seconds}
            for command in commands
        ],
    }


def _plan_bytes(document: dict) -> bytes:
    payload = (json_text(document) + "\n").encode("utf-8")
    if len(payload) > MAX_PLAN_BYTES:
        raise PkgFlightError(ErrorCode.CONFIG_INVALID, "Check plan exceeds its size limit.")
    return payload


def make_plan(root: Path, requested_profile: str | None) -> tuple[dict, bytes]:
    context = _context(root)
    if requested_profile is not None and PolicyProfile(requested_profile) is not context.config.policy.profile:
        raise PkgFlightError(ErrorCode.POLICY_BLOCKED, "The requested profile differs from repository policy.")
    document = plan_document(context)
    return document, _plan_bytes(document)


def _read_approval(plan: Path, approval: str | None) -> bytes:
    if approval is None:
        raise PkgFlightError(ErrorCode.AUTHORITY_MISSING, "Review the plan and supply its --plan-digest.")
    try:
        require_digest(approval)
    except ValueError as error:
        raise PkgFlightError(ErrorCode.ARGUMENT_INVALID, str(error)) from error
    try:
        content = read_bytes(plan.parent, plan.name, max_bytes=MAX_PLAN_BYTES)
    except (OSError, RuntimeError, UnsafePathError) as error:
        raise PkgFlightError(ErrorCode.EVIDENCE_INVALID, "Approved plan is missing or unsafe.") from error
    if digest_bytes(content) != approval:
        raise PkgFlightError(ErrorCode.EVIDENCE_INVALID, "Approved plan digest does not match its bytes.")
    return content


def _run_commands(context: CheckContext) -> tuple[CommandObservation, ...]:
    if (
        not context.profile.can_run_commands
        or _preflight(context).status is not DecisionStatus.QUALIFIED
        or not any(command.required for command in context.profile.commands)
    ):
        return ()
    if context.inventory.commit is None:
        raise PkgFlightError(ErrorCode.SOURCE_UNRESOLVED, "Source commit is unavailable for approved checks.")
    observations = []
    for command in context.profile.commands:
        with TemporaryDirectory(prefix="pkgflight-check-") as work:
            snapshot = Path(work) / "source"
            try:
                copy_committed_source(context.root, context.inventory.commit, snapshot)
            except (OSError, RuntimeError, ValueError):
                observations.append(CommandObservation(command, GateStatus.ERROR, GateReason.EXECUTION_ERROR))
                break
            observations.append(run_check(command, snapshot, approved=True))
    return tuple(observations)


def approve_plan(repo: Path, plan: Path, approval: str | None) -> ApprovedPlan:
    approved = _read_approval(plan, approval)
    context = _context(repo)
    if approved != _plan_bytes(plan_document(context)):
        raise PkgFlightError(ErrorCode.EVIDENCE_INVALID, "Plan no longer matches the observed source and policy.")
    if context.profile.stage is not QualificationStage.SOURCE:
        raise PkgFlightError(ErrorCode.POLICY_BLOCKED, "The inspection-only profile cannot run checks.")
    return ApprovedPlan(context, approved)


def execute_plan(approved: ApprovedPlan) -> dict:
    context = approved.context
    observations = _run_commands(context)
    if observations and approved.content != _plan_bytes(plan_document(_context(context.root))):
        raise PkgFlightError(ErrorCode.EVIDENCE_INVALID, "Source or policy changed during approved checks.")
    return build_report(context, observations)


def build_report(context: CheckContext, observations: tuple[CommandObservation, ...] = ()) -> dict:
    command_assessment = assess_commands(context.profile, observations)
    facts = context.source.facts()
    if context.profile.stage is QualificationStage.SOURCE:
        facts[GateId.G04] = command_assessment.gate_fact
    policy = context.config.policy
    binding = context.source.subject_sha256
    stage = context.profile.stage
    gates = evaluate_gates(policy, facts, subject_sha256=binding, stage=stage)
    decision = summarise(gates, policy, subject_sha256=binding, stage=stage)
    document = check_document(context.inventory, context.config, context.source, stage, gates,
                              command_assessment.observations, decision)
    if recheck_report(document, context.config, context.source, context.profile) != decision:
        raise PkgFlightError(ErrorCode.EVIDENCE_INVALID, "The generated check report did not match its evidence.")
    return document
