"""Deterministic static observations and report projections."""

import json
from typing import TYPE_CHECKING

from .types import ErrorCode, FindingV1, InventoryV1, PkgFlightError

if TYPE_CHECKING:
    from .config import LoadedPolicyV1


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
