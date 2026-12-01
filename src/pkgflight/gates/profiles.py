"""Reviewable source-check policy and explicit per-command outcomes."""

from collections.abc import Iterable
from dataclasses import dataclass

from packaging.requirements import Requirement

from ..adapters.runner import CheckCommand, CommandObservation
from ..config import QualificationStage, required_gates
from ..types import GateId, GateStatus, InventoryV1, PolicyProfile, PolicyV1, normalize_distribution_name
from .evaluate import GateFact, GateReason


_BACKENDS = {
    "setuptools.build_meta": "setuptools",
    "hatchling.build": "hatchling",
    "flit_core.buildapi": "flit-core",
}
_BINARY_SUFFIXES = (".so", ".pyd", ".dylib")


def backend_distribution(backend: str | None) -> str | None:
    return _BACKENDS.get(backend)


@dataclass(frozen=True, slots=True)
class ProfilePlan:
    stage: QualificationStage
    gate_ids: tuple[GateId, ...]
    commands: tuple[CheckCommand, ...]
    warnings_as_errors: bool
    block_reason: GateReason | None

    @property
    def can_run_commands(self) -> bool:
        return self.stage is QualificationStage.SOURCE and self.block_reason is None


@dataclass(frozen=True, slots=True)
class CommandAssessment:
    observations: tuple[CommandObservation, ...]
    gate_fact: GateFact


def _recognised_backend(inventory: InventoryV1) -> bool:
    expected = backend_distribution(inventory.build_backend)
    if expected is None or inventory.backend_path:
        return False
    try:
        requirements = tuple(Requirement(value) for value in inventory.build_requires)
    except ValueError:
        return False
    return any(
        normalize_distribution_name(requirement.name) == expected and requirement.url is None
        for requirement in requirements
    )


def _unambiguous_layout(inventory: InventoryV1, targets: Iterable[str]) -> bool:
    tracked = set(inventory.tracked_paths)
    packages = set(inventory.package_layout)
    source_roots = set()
    for name in {target.split(".", 1)[0] for target in targets}:
        candidates = (
            (".", name in packages),
            (".", f"{name}.py" in tracked),
            ("src", f"src/{name}" in packages),
            ("src", f"src/{name}.py" in tracked),
        )
        matches = [root for root, present in candidates if present]
        if len(matches) != 1:
            return False
        source_roots.update(matches)
    return len(source_roots) == 1


def _profile_blocker(inventory: InventoryV1, policy: PolicyV1) -> GateReason | None:
    if inventory.binary_extension_declared or any(path.endswith(_BINARY_SUFFIXES) for path in inventory.tracked_paths):
        return GateReason.BINARY_EXTENSION_UNSUPPORTED
    if not _recognised_backend(inventory):
        return GateReason.UNSUPPORTED_BACKEND
    if not _unambiguous_layout(inventory, policy.settings["project"]["import_targets"]):
        return GateReason.UNSUPPORTED_LAYOUT
    return None


def plan_profile(policy: PolicyV1, inventory: InventoryV1) -> ProfilePlan:
    commands = tuple(
        CheckCommand(item["id"], item["argv"], item["timeout_seconds"], item["required"])
        for item in policy.settings["checks"]["commands"]
    )
    if policy.profile is PolicyProfile.INSPECTION_ONLY:
        stage = QualificationStage.INSPECTION
        blocker = None
    else:
        stage = QualificationStage.SOURCE
        blocker = _profile_blocker(inventory, policy)
    return ProfilePlan(stage, required_gates(policy, stage), commands, policy.warnings_as_errors, blocker)


def _command_outcome(plan: ProfilePlan, ordered: tuple[CommandObservation, ...]) -> tuple[GateStatus, GateReason]:
    if not plan.can_run_commands:
        return GateStatus.SKIP, GateReason.COMMAND_NOT_APPROVED
    if not any(record.command.required for record in ordered):
        return GateStatus.ERROR, GateReason.NO_REQUIRED_COMMANDS
    if any(record.command.required and record.status is GateStatus.FAIL for record in ordered):
        return GateStatus.FAIL, GateReason.CHECK_FAILED
    if errors := [record for record in ordered if record.status is GateStatus.ERROR]:
        return GateStatus.ERROR, errors[0].reason
    if any(record.status is GateStatus.SKIP for record in ordered):
        return GateStatus.SKIP, GateReason.COMMAND_NOT_RUN
    if any(record.status is GateStatus.WARN and record.command.required for record in ordered):
        return GateStatus.WARN, GateReason.CHECK_WARNING
    if plan.warnings_as_errors and any(record.status is not GateStatus.PASS for record in ordered):
        return GateStatus.WARN, GateReason.CHECK_WARNING
    return GateStatus.PASS, GateReason.OK


def assess_commands(plan: ProfilePlan, observations: Iterable[CommandObservation]) -> CommandAssessment:
    expected = {command.command_id: command for command in plan.commands}
    seen: dict[str, CommandObservation] = {}
    for observation in observations:
        name = observation.command.command_id
        if name in seen or expected.get(name) != observation.command:
            raise ValueError("duplicate or mismatched command evidence")
        seen[name] = observation
    if seen and not plan.can_run_commands:
        raise ValueError("command evidence is outside the approved profile")
    ordered = tuple(
        seen.get(command.command_id)
        or CommandObservation(command, GateStatus.SKIP, GateReason.COMMAND_NOT_RUN)
        for command in sorted(plan.commands, key=lambda item: item.command_id)
    )
    status, reason = _command_outcome(plan, ordered)
    evidence = tuple(record.gate_fact().evidence_sha256[0] for record in ordered)
    failed_commands = ", ".join(record.command.command_id for record in ordered if record.status is not GateStatus.PASS)
    summary = f"Source command assessment: {reason.value}."
    if failed_commands:
        summary += f" Nonpassing commands: {failed_commands[:800]}."
    return CommandAssessment(ordered, GateFact(status, reason, summary, evidence))
