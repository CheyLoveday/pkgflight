"""Deterministic static observations and report projections."""

from collections.abc import Callable
from datetime import datetime
import json
from pathlib import Path
import platform
from typing import TYPE_CHECKING

from .types import (
    DecisionStatus, ErrorCode, FindingV1, GateId, GateResultV1, GateStatus, InventoryV1, PkgFlightError,
    QualificationDecisionV1, require_digest,
)

if TYPE_CHECKING:
    from .adapters.indexes import ReadbackResult
    from .adapters.runner import CommandObservation
    from .config import LoadedPolicyV1
    from .evidence.handoff import ArtifactLocator
    from .gates.profiles import ProfilePlan
    from .gates.source import SourceAssessment


def release_handoff(
    root: Path, expected_id: str, *, stage: "ReadbackResult | None", locator: "ArtifactLocator | None",
    fetch_archive: Callable[["ArtifactLocator", int], bytes] | None, checked_at: datetime, review_until: datetime,
) -> dict:
    """Prepare a release review packet from an independently verified bundle and stage readback."""
    from .evidence.handoff import make_handoff

    return make_handoff(root, expected_id, stage=stage, locator=locator, fetch_archive=fetch_archive,
                        checked_at=checked_at, review_until=review_until)


def _source_observation(inventory: InventoryV1) -> str:
    if inventory.commit is None:
        return "unknown"
    if inventory.detached or inventory.changed_paths or inventory.untracked_paths:
        return "failure"
    return "observed"


def _identity_observation(inventory: InventoryV1, metadata_invalid: bool, mismatch: bool) -> str:
    if metadata_invalid or mismatch:
        return "failure"
    if inventory.tag_commit is None or inventory.commit is None:
        return "unknown"
    return "observed" if inventory.tag_commit == inventory.commit else "failure"


def static_document(
    command: str, inventory: InventoryV1, policy: "LoadedPolicyV1 | None",
    config_error: PkgFlightError | None, path_findings: tuple[FindingV1, ...],
) -> tuple[dict, int]:
    findings = list(dict.fromkeys((*inventory.findings, *path_findings)))
    if config_error is not None:
        findings.append(FindingV1(config_error.code, str(config_error)))
    mismatch = policy is not None and inventory.distribution is not None and (
        policy.policy.settings["project"]["distribution"] != inventory.distribution
    )
    if mismatch:
        findings.append(FindingV1(
            ErrorCode.POLICY_BLOCKED, "Policy distribution does not match the observed project name.",
        ))
    invalid = any(finding.code is ErrorCode.CONFIG_INVALID for finding in findings)
    config_status = "observed" if policy is not None else "failure" if config_error else "unknown"
    observations = {
        "G00": {"status": config_status},
        "G01": {"status": _source_observation(inventory)},
        "G02": {"status": _identity_observation(
            inventory, any(finding.path == "pyproject.toml" and finding.code is ErrorCode.CONFIG_INVALID
                           for finding in inventory.findings), mismatch,
        )},
        "G03": {"status": "failure" if path_findings else "observed" if inventory.commit else "unknown"},
    }
    document = {
        "schema_version": "pkgflight-static-report/v1",
        "command": command,
        "status": "BLOCKED" if findings else "READY",
        "qualification": "NOT_RUN",
        "inventory": inventory.to_dict(),
        "config": {
            "status": config_status,
            "path": policy.config_path if policy else None,
            "profile": policy.policy.profile.value if policy else None,
            "raw_sha256": policy.raw_sha256 if policy else None,
            "resolved_sha256": policy.resolved_sha256 if policy else None,
        },
        "observations": observations,
        "findings": [finding.to_dict() for finding in findings],
    }
    return document, 3 if invalid else 2 if findings else 0


def json_text(document: dict) -> str:
    return json.dumps(document, sort_keys=True, ensure_ascii=False, separators=(",", ":"), allow_nan=False)


def static_text(document: dict) -> str:
    lines = [f"{document['command']}: {document['status']} (static inspection)"]
    inventory = document["inventory"]
    if inventory["distribution"] is not None:
        version = inventory["version"] or "unknown version"
        lines.append(f"Project: {inventory['distribution']} {version}")
    lines.extend(f"  {gate}: {item['status']}" for gate, item in document["observations"].items())
    for finding in document["findings"]:
        location = f" ({finding['path']})" if finding["path"] else ""
        lines.append(f"  {finding['code']}: {finding['summary']}{location}")
    lines.append("Release qualification: not run")
    return "\n".join(lines)


CHECK_REPORT_SCHEMA = "pkgflight-check-report/v1"
_CHECK_FIELDS = frozenset({
    "schema_version", "scope", "source_commit", "subject_sha256", "policy", "gates", "commands",
    "source_evidence", "artifacts", "decision", "observations",
})
_COMMAND_FIELDS = frozenset({
    "command_id", "argv_sha256", "required", "timeout_seconds", "status", "reason_code",
    "exit_code", "signal_number", "truncated_stream", "stdout_sha256", "stderr_sha256",
})


def check_document(
    inventory: InventoryV1, policy: "LoadedPolicyV1", source: "SourceAssessment", scope: str,
    gates: tuple[GateResultV1, ...], commands: "tuple[CommandObservation, ...]",
    decision: QualificationDecisionV1,
) -> dict:
    ordered = sorted(commands, key=lambda item: item.command.command_id)
    return {
        "schema_version": CHECK_REPORT_SCHEMA,
        "scope": str(scope),
        "source_commit": inventory.commit,
        "subject_sha256": source.subject_sha256,
        "policy": {"raw_sha256": policy.raw_sha256, "resolved_sha256": policy.resolved_sha256},
        "gates": [result.to_dict() for result in sorted(gates, key=lambda item: item.gate_id)],
        "commands": [item.to_dict() for item in ordered],
        "source_evidence": [json.loads(item.content) for item in source.evidence],
        "artifacts": [],
        "decision": decision.to_dict(),
        "observations": {
            "python": platform.python_version(),
            "platform": platform.system(),
            "duration_ms": {item.command.command_id: item.duration_ms for item in ordered
                            if item.status is not GateStatus.SKIP},
        },
    }


def check_text(document: dict) -> str:
    lines = [f"Check {document['scope']}: {document['decision']['status']}"]
    lines.extend(f"  {gate['gate_id']}: {gate['status']} ({gate['reason_code']})" for gate in document["gates"])
    lines.extend(f"  {command['command_id']}: {command['status']} ({command['reason_code']})"
                 for command in document["commands"])
    return "\n".join(lines)


def _read_command_records(document: list, profile: "ProfilePlan") -> tuple:
    from .adapters.runner import CommandObservation
    from .gates.evaluate import GateReason

    if not isinstance(document, list):
        raise ValueError("invalid command collection")
    expected = {item.command_id: item for item in profile.commands}
    seen = set()
    observations = []
    for record in document:
        if not isinstance(record, dict) or set(record) != _COMMAND_FIELDS:
            raise ValueError("invalid command record schema")
        name = record["command_id"]
        command = expected.get(name)
        if (
            name in seen or command is None or record["argv_sha256"] != command.argv_sha256
            or record["required"] is not command.required or record["timeout_seconds"] != command.timeout_seconds
            or type(record["timeout_seconds"]) is not int
        ):
            raise ValueError("wrong command identity")
        seen.add(name)
        status, reason = GateStatus(record["status"]), GateReason(record["reason_code"])
        code, found_signal, limit = record["exit_code"], record["signal_number"], record["truncated_stream"]
        if code is not None and (type(code) is not int or code < 0):
            raise ValueError("invalid command exit code")
        if found_signal is not None and (type(found_signal) is not int or found_signal <= 0):
            raise ValueError("invalid command signal")
        if limit not in (None, "stdout", "stderr"):
            raise ValueError("invalid command output cap")
        if status is GateStatus.PASS and (code != 0 or found_signal is not None or limit or reason is not GateReason.OK):
            raise ValueError("passing command has no successful exit receipt")
        if status is GateStatus.FAIL and (not code or found_signal is not None or limit
                                          or reason is not GateReason.CHECK_FAILED):
            raise ValueError("failed command has no failing exit receipt")
        if status is GateStatus.SKIP and (code is not None or found_signal is not None or limit):
            raise ValueError("skipped command claims execution")
        if (reason is GateReason.OK) != (status is GateStatus.PASS):
            raise ValueError("invalid passing command reason")
        require_digest(record["stdout_sha256"])
        require_digest(record["stderr_sha256"])
        observations.append(CommandObservation(command, status, reason, code, found_signal, limit))
    return tuple(observations)


def recheck_report(
    document: dict, policy: "LoadedPolicyV1", source: "SourceAssessment", profile: "ProfilePlan",
) -> QualificationDecisionV1:
    """Recheck report structure and receipt bindings against separately supplied source facts."""
    from .config import QualificationStage
    from .gates.evaluate import GateReason, summarise
    from .gates.profiles import assess_commands
    from .gates.source import digest_bytes

    def decision(status: DecisionStatus, reason: str) -> QualificationDecisionV1:
        return QualificationDecisionV1(status, profile.gate_ids, (reason,))

    try:
        if (
            set(document) != _CHECK_FIELDS or document["schema_version"] != CHECK_REPORT_SCHEMA
            or document["scope"] != profile.stage or document["subject_sha256"] != source.subject_sha256
            or document["artifacts"] != []
            or document["policy"] != {"raw_sha256": policy.raw_sha256, "resolved_sha256": policy.resolved_sha256}
            or document["source_evidence"] != [json.loads(item.content) for item in source.evidence]
        ):
            return decision(DecisionStatus.INVALID, "INVALID_REPORT_BINDING")
        original_commit = json.loads(source.evidence[1].content)["observation"]["commit"]
        if document["source_commit"] != original_commit:
            return decision(DecisionStatus.INVALID, "INVALID_REPORT_BINDING")
        gates = tuple(GateResultV1(**record) for record in document["gates"])
        summary = summarise(gates, policy.policy, subject_sha256=source.subject_sha256, stage=profile.stage)
        if summary.status is DecisionStatus.INVALID:
            return summary
        by_gate = {item.gate_id: item for item in gates}
        for item in source.evidence:
            observed = by_gate.get(item.gate)
            if observed is None:
                return decision(DecisionStatus.INCOMPLETE, f"{item.gate}:MISSING_EVIDENCE")
            if (
                observed.status is not item.fact.status or observed.reason_code != item.fact.reason
                or observed.evidence_sha256 != item.fact.evidence_sha256
                or observed.summary != item.fact.summary
            ):
                return decision(DecisionStatus.INVALID, f"{item.gate}:WRONG_SOURCE_EVIDENCE")
        if document["commands"] is None:
            return decision(DecisionStatus.INCOMPLETE, "MISSING_COMMAND_RECEIPT")
        commands = _read_command_records(document["commands"], profile)
        if len(commands) < len(profile.commands):
            return decision(DecisionStatus.INCOMPLETE, "MISSING_COMMAND_RECEIPT")
        if profile.stage is QualificationStage.SOURCE:
            result = by_gate.get(GateId.G04)
            if result is None:
                return decision(DecisionStatus.INCOMPLETE, "G04:MISSING_EVIDENCE")
            if result.reason_code == GateReason.BLOCKED_BY_DEPENDENCY:
                if any(observation.status is not GateStatus.SKIP for observation in commands):
                    return decision(DecisionStatus.INVALID, "G04:COMMAND_CONTRADICTS_DEPENDENCY")
            else:
                observed = assess_commands(profile, commands).gate_fact
                hashes = tuple(sorted(digest_bytes(json_text(item).encode("utf-8")) for item in document["commands"]))
                if (result.status is not observed.status or result.reason_code != observed.reason
                        or result.evidence_sha256 != hashes or result.summary != observed.summary):
                    return decision(DecisionStatus.INVALID, "G04:WRONG_COMMAND_EVIDENCE")
        if document["decision"] != summary.to_dict():
            return decision(DecisionStatus.INVALID, "INCONSISTENT_DECISION")
        return summary
    except (KeyError, IndexError, TypeError, ValueError):
        return decision(DecisionStatus.INVALID, "INVALID_REPORT_RECORD")
