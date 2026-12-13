"""Bind the static source observations to the source-phase gates."""

from dataclasses import dataclass
from fnmatch import fnmatchcase
import hashlib
import json

from packaging.specifiers import SpecifierSet

from ..config import LoadedPolicyV1
from ..paths import UnsafePathError, validate_paths
from ..types import ErrorCode, GateId, GateStatus, InventoryV1
from .evaluate import GateFact, GateReason


SOURCE_PYTHON_MATRIX = ("3.11.13", "3.12.3", "3.13.13", "3.14.11")
_PYTHON_CELLS = {version.rsplit(".", 1)[0]: version for version in SOURCE_PYTHON_MATRIX}
_ALWAYS_FORBIDDEN = frozenset({".env", ".git", ".venv", "__pycache__", ".pytest_cache"})


def source_json_bytes(document: dict) -> bytes:
    return json.dumps(document, sort_keys=True, separators=(",", ":"), ensure_ascii=False,
                      allow_nan=False).encode("utf-8")


def digest_bytes(content: bytes) -> str:
    return "sha256:" + hashlib.sha256(content).hexdigest()


@dataclass(frozen=True, slots=True)
class SourceEvidence:
    gate: GateId
    content: bytes
    fact: GateFact


@dataclass(frozen=True, slots=True)
class SourceAssessment:
    subject_sha256: str
    evidence: tuple[SourceEvidence, ...]

    def facts(self) -> dict[GateId, GateFact]:
        return {item.gate: item.fact for item in self.evidence}


def _evidence(
    subject: str, gate: GateId, data: dict, reason: GateReason, summary: str,
) -> SourceEvidence:
    content = source_json_bytes({
        "schema_version": "pkgflight-source-evidence/v1",
        "subject_sha256": subject,
        "gate_id": gate.value,
        "reason_code": reason.value,
        "observation": data,
    })
    status = GateStatus.PASS if reason is GateReason.OK else GateStatus.FAIL
    return SourceEvidence(gate, content, GateFact(status, reason, summary, (digest_bytes(content),)))


def _source_reason(inventory: InventoryV1) -> tuple[GateReason, str]:
    if inventory.commit is None or inventory.detached is None:
        return GateReason.SOURCE_UNRESOLVED, "A full Git commit and worktree state are required."
    if inventory.detached:
        return GateReason.SOURCE_DETACHED, "Source qualification requires a branch checkout."
    if inventory.tag_commit is not None and inventory.tag_commit != inventory.commit:
        return GateReason.TAG_MOVED, "The intended version tag resolves to a different commit."
    if inventory.untracked_paths:
        return GateReason.UNTRACKED_INPUTS, "The checkout contains untracked inputs."
    if inventory.changed_paths:
        return GateReason.SOURCE_DIRTY, "The checkout contains staged or modified inputs."
    return GateReason.OK, "Exact Git commit observed in a clean checkout."


def _identity_reason(inventory: InventoryV1, config: LoadedPolicyV1) -> tuple[GateReason, str]:
    if any(item.code is ErrorCode.CONFIG_INVALID for item in inventory.findings) or not all((
        inventory.distribution, inventory.raw_distribution, inventory.version, inventory.raw_version,
        inventory.requires_python, inventory.build_backend,
    )):
        return GateReason.METADATA_UNRESOLVED, "Static name, version, Python and backend metadata are required."
    project = config.policy.settings["project"]
    if inventory.hatch_version_path is not None:
        sources = {f"src/{target.split('.')[0]}/__about__.py" for target in project["import_targets"]}
        if (config.policy.schema_version != "pkgflight-config/v1.1"
                or inventory.hatch_version_path not in sources
                or inventory.hatch_version_path not in inventory.tracked_paths):
            return GateReason.METADATA_UNRESOLVED, "Hatch version lookup requires a v1.1 policy and tracked import target."
    if inventory.distribution != project["distribution"]:
        return GateReason.DISTRIBUTION_MISMATCH, "Normalised project and policy distributions differ."
    if inventory.raw_distribution != config.distribution_spelling:
        return GateReason.RAW_DISTRIBUTION_MISMATCH, "Project and policy distribution spellings differ."
    if inventory.raw_version != inventory.version:
        return GateReason.RAW_VERSION_MISMATCH, "The static version does not use its exact PEP 440 spelling."
    if (
        inventory.tag != f"v{inventory.version}"
        or inventory.tag_commit is None
        or inventory.tag_commit != inventory.commit
    ):
        return GateReason.VERSION_TAG_MISMATCH, "The exact version tag must bind the observed commit."
    compatible = SpecifierSet(inventory.requires_python)
    if any(cell not in _PYTHON_CELLS or not compatible.contains(_PYTHON_CELLS[cell])
           for cell in project["supported_python"]):
        return GateReason.UNSUPPORTED_PYTHON, "Declared Python cells must match supported interpreter versions."
    return GateReason.OK, "Project metadata, reviewed policy, Python cells and exact tag agree."


def _unsafe_paths(inventory: InventoryV1, config: LoadedPolicyV1) -> tuple[tuple[str, ...], str | None]:
    candidates = set(inventory.tracked_paths + inventory.changed_paths + inventory.untracked_paths)
    try:
        paths = validate_paths(candidates)
    except UnsafePathError as error:
        return (), str(error)
    patterns = config.policy.settings["artifacts"]["forbidden_globs"]
    unsafe = {
        finding.path for finding in inventory.findings
        if finding.code is ErrorCode.SOURCE_UNRESOLVED and finding.path is not None
    }
    for path in paths:
        if _ALWAYS_FORBIDDEN.intersection(part.casefold() for part in path.split("/")) or any(
            fnmatchcase(path, pattern) or fnmatchcase(path, pattern.removeprefix("**/"))
            for pattern in patterns
        ):
            unsafe.add(path)
    return tuple(sorted(unsafe)), None


def assess_source(
    inventory: InventoryV1, config: LoadedPolicyV1, profile_blocker: GateReason | None = None,
) -> SourceAssessment:
    source_binding = {
        "schema_version": "pkgflight-source-subject/v1",
        "commit": inventory.commit,
        "tag": inventory.tag,
        "tag_commit": inventory.tag_commit,
        "raw_policy_sha256": config.raw_sha256,
        "resolved_policy_sha256": config.resolved_sha256,
    }
    subject = digest_bytes(source_json_bytes(source_binding))
    unsafe, path_error = _unsafe_paths(inventory, config)
    if unsafe or path_error:
        path_reason = GateReason.UNSAFE_SOURCE_PATH
        path_summary = "Unsafe source paths were observed."
    elif inventory.commit is None:
        path_reason = GateReason.SOURCE_UNRESOLVED
        path_summary = "An exact source inventory is required."
    else:
        path_reason = GateReason.OK
        path_summary = "Source paths passed lexical and recorded filesystem checks."
    project = config.policy.settings["project"]
    identity = _identity_reason(inventory, config)
    if identity[0] is GateReason.OK and profile_blocker is not None:
        identity = profile_blocker, "Project metadata is outside the source qualification profile."
    return SourceAssessment(subject, (
        _evidence(subject, GateId.G00, source_binding | {"config_path": config.config_path},
                  GateReason.OK, "Repository configuration validated against the closed schema."),
        _evidence(subject, GateId.G01, {
            "commit": inventory.commit, "tag_commit": inventory.tag_commit, "detached": inventory.detached,
            "changed_paths": list(inventory.changed_paths), "untracked_paths": list(inventory.untracked_paths),
        }, *_source_reason(inventory)),
        _evidence(subject, GateId.G02, {
            "distribution": inventory.distribution, "raw_distribution": inventory.raw_distribution,
            "policy_distribution": config.distribution_spelling, "version": inventory.version,
            "raw_version": inventory.raw_version, "requires_python": inventory.requires_python,
            "supported_python": list(project["supported_python"]), "backend": inventory.build_backend,
            "tag": inventory.tag,
            **({"hatch_version_path": inventory.hatch_version_path} if inventory.hatch_version_path else {}),
        }, *identity),
        _evidence(subject, GateId.G03, {
            "tracked_paths": list(inventory.tracked_paths), "unsafe_paths": list(unsafe),
            "path_validation_error": path_error,
        }, path_reason, path_summary),
    ))
