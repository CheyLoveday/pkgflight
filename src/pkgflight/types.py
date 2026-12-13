"""Immutable values shared by inspection, policy, and evidence."""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass, fields
from enum import StrEnum
import re
from types import MappingProxyType
import unicodedata

from packaging.utils import canonicalize_name
from packaging.version import Version


class GateId(StrEnum):
    G00 = "G00"
    G01 = "G01"
    G02 = "G02"
    G03 = "G03"
    G04 = "G04"
    G05 = "G05"
    G06 = "G06"
    G07 = "G07"
    G08 = "G08"
    G09 = "G09"
    G10 = "G10"
    G11 = "G11"
    G12 = "G12"
    G13 = "G13"
    G14 = "G14"
    G15 = "G15"


class GateStatus(StrEnum):
    PASS = "pass"
    FAIL = "fail"
    WARN = "warn"
    SKIP = "skip"
    ERROR = "error"


class DecisionStatus(StrEnum):
    QUALIFIED = "QUALIFIED"
    BLOCKED = "BLOCKED"
    INCOMPLETE = "INCOMPLETE"
    INVALID = "INVALID"


class PolicyProfile(StrEnum):
    PURE_PYTHON = "pure-python"
    INSPECTION_ONLY = "inspection-only"


class ErrorCode(StrEnum):
    ARGUMENT_INVALID = "ARGUMENT_INVALID"
    CONFIG_INVALID = "CONFIG_INVALID"
    SOURCE_UNRESOLVED = "SOURCE_UNRESOLVED"
    POLICY_BLOCKED = "POLICY_BLOCKED"
    EXECUTION_FAILED = "EXECUTION_FAILED"
    BUILD_FAILED = "BUILD_FAILED"
    ARTIFACT_INVALID = "ARTIFACT_INVALID"
    EVIDENCE_INVALID = "EVIDENCE_INVALID"
    STAGING_INCOMPLETE = "STAGING_INCOMPLETE"
    AUTHORITY_MISSING = "AUTHORITY_MISSING"
    PUBLICATION_INCOMPLETE = "PUBLICATION_INCOMPLETE"
    DEPENDENCY_MISSING = "DEPENDENCY_MISSING"
    NOT_IMPLEMENTED = "NOT_IMPLEMENTED"


class PkgFlightError(Exception):
    """An error safe to report at the command boundary."""

    def __init__(self, code: ErrorCode, message: str, *, gate_id: GateId | None = None,
                 candidate_id: str | None = None, hint: str | None = None) -> None:
        super().__init__(message)
        self.code = ErrorCode(code)
        self.gate_id = None if gate_id is None else GateId(gate_id)
        self.candidate_id = None if candidate_id is None else require_digest(candidate_id)
        self.hint = hint


def normalize_distribution_name(value: str) -> str:
    return canonicalize_name(value, validate=True)


def normalize_version(value: str) -> str:
    return str(Version(value))


def normalize_repo_path(value: str) -> str:
    """Validate canonical POSIX spelling without resolving the filesystem."""
    if (
        not isinstance(value, str) or not value or "\\" in value or ":" in value
        or any(ord(char) < 32 or 0xD800 <= ord(char) <= 0xDFFF for char in value)
        or any(part in {"", ".", ".."} for part in value.split("/"))
        or not unicodedata.is_normalized("NFC", value)
    ):
        raise ValueError("expected a canonical repository-relative POSIX path")
    return value


def require_digest(value: str) -> str:
    if not isinstance(value, str) or re.fullmatch(r"sha256:[0-9a-f]{64}", value) is None:
        raise ValueError("expected a lowercase SHA-256 digest with its sha256: prefix")
    return value


def require_command_id(value: str) -> str:
    if not isinstance(value, str) or re.fullmatch(r"[a-z][a-z0-9-]{1,49}", value) is None:
        raise ValueError("invalid check command ID")
    return value


def _require_version(value: str, expected: str) -> None:
    if value != expected:
        raise ValueError(f"unsupported schema version {value!r}; expected {expected}")


def _unique_tuple(values, convert) -> tuple:
    if not isinstance(values, (list, tuple)):
        raise ValueError("expected a sequence")
    result = tuple(convert(value) for value in values)
    if len(result) != len(set(result)):
        raise ValueError("sequence contains duplicate entries")
    return result


def _freeze_json(value):
    if isinstance(value, Mapping) and all(isinstance(key, str) for key in value):
        return MappingProxyType({key: _freeze_json(item) for key, item in value.items()})
    if isinstance(value, (list, tuple)):
        return tuple(_freeze_json(item) for item in value)
    if value is None or type(value) in {str, int, bool}:
        return value
    raise ValueError("value is outside the v1 JSON data model")


def _project_json(value):
    if isinstance(value, Mapping):
        return {key: _project_json(item) for key, item in value.items()}
    if isinstance(value, tuple):
        return [_project_json(item) for item in value]
    if isinstance(value, StrEnum):
        return value.value
    return value


@dataclass(frozen=True, slots=True)
class FindingV1:
    code: ErrorCode
    summary: str
    path: str | None = None

    def __post_init__(self) -> None:
        object.__setattr__(self, "code", ErrorCode(self.code))
        if not isinstance(self.summary, str) or not self.summary:
            raise ValueError("finding summary is required")
        if self.path is not None:
            normalize_repo_path(self.path)

    def to_dict(self) -> dict:
        return {"code": self.code.value, "summary": self.summary, "path": self.path}


@dataclass(frozen=True, slots=True)
class InventoryV1:
    distribution: str | None = None
    version: str | None = None
    raw_distribution: str | None = None
    raw_version: str | None = None
    requires_python: str | None = None
    build_backend: str | None = None
    build_requires: tuple[str, ...] = ()
    backend_path: tuple[str, ...] = ()
    binary_extension_declared: bool = False
    scripts: tuple[tuple[str, str], ...] = ()
    package_layout: tuple[str, ...] = ()
    commit: str | None = None
    detached: bool | None = None
    tag: str | None = None
    tag_commit: str | None = None
    tracked_paths: tuple[str, ...] = ()
    changed_paths: tuple[str, ...] = ()
    untracked_paths: tuple[str, ...] = ()
    findings: tuple[FindingV1, ...] = ()
    schema_version: str = "pkgflight-inventory/v1"
    hatch_version_path: str | None = None

    def __post_init__(self) -> None:
        _require_version(self.schema_version, "pkgflight-inventory/v1")
        if self.distribution is not None:
            object.__setattr__(self, "distribution", normalize_distribution_name(self.distribution))
        if self.version is not None:
            object.__setattr__(self, "version", normalize_version(self.version))
        if self.raw_distribution is not None and normalize_distribution_name(
            self.raw_distribution
        ) != self.distribution:
            raise ValueError("raw and normalised distribution observations disagree")
        if self.raw_version is not None and normalize_version(self.raw_version) != self.version:
            raise ValueError("raw and normalised version observations disagree")
        for name in ("commit", "tag_commit"):
            sha = getattr(self, name)
            if sha is not None and re.fullmatch(r"[0-9a-f]{40}", sha) is None:
                raise ValueError(f"{name} must be a full SHA-1 Git object ID")
        for name in ("package_layout", "tracked_paths", "changed_paths", "untracked_paths"):
            object.__setattr__(self, name, _unique_tuple(getattr(self, name), normalize_repo_path))
        for name in ("build_requires", "backend_path"):
            container = getattr(self, name)
            if not isinstance(container, (list, tuple)) or not all(
                isinstance(item, str) and item for item in container
            ):
                raise ValueError(f"{name} must contain nonempty strings")
            object.__setattr__(self, name, tuple(container))
        if type(self.binary_extension_declared) is not bool:
            raise ValueError("binary_extension_declared must be Boolean")
        script_pairs = tuple(tuple(pair) for pair in self.scripts if isinstance(pair, (list, tuple)))
        if len(script_pairs) != len(self.scripts) or any(
            len(pair) != 2 or not all(isinstance(item, str) and item for item in pair)
            for pair in script_pairs
        ):
            raise ValueError("script entries must be name/target pairs")
        if len({name for name, _ in script_pairs}) != len(script_pairs):
            raise ValueError("duplicate script name")
        object.__setattr__(self, "scripts", script_pairs)
        findings = tuple(
            FindingV1(**item) if isinstance(item, Mapping) else item for item in self.findings
        )
        if not all(isinstance(item, FindingV1) for item in findings):
            raise ValueError("invalid inventory finding")
        object.__setattr__(self, "findings", findings)
        if self.detached is not None and type(self.detached) is not bool:
            raise ValueError("detached must be a Boolean observation or unknown")
        for name in ("requires_python", "build_backend", "tag"):
            value = getattr(self, name)
            if value is not None and (not isinstance(value, str) or not value):
                raise ValueError(f"{name} must be nonempty text or unknown")

    def to_dict(self) -> dict:
        return {
            field.name: _project_json(getattr(self, field.name))
            for field in fields(self) if field.name != "findings"
            and (field.name != "hatch_version_path" or self.hatch_version_path is not None)
        } | {"findings": [finding.to_dict() for finding in self.findings]}


@dataclass(frozen=True, slots=True)
class PolicyV1:
    """Closed policy selector and immutable settings from validated repository config."""

    profile: PolicyProfile
    settings: Mapping
    extra_required_gates: tuple[GateId, ...] = ()
    warnings_as_errors: bool = True
    schema_version: str = "pkgflight-config/v1"

    def __post_init__(self) -> None:
        if self.schema_version != "pkgflight-config/v1.1":
            _require_version(self.schema_version, "pkgflight-config/v1")
        object.__setattr__(self, "profile", PolicyProfile(self.profile))
        object.__setattr__(self, "extra_required_gates", _unique_tuple(self.extra_required_gates, GateId))
        if type(self.warnings_as_errors) is not bool:
            raise ValueError("warnings_as_errors must be Boolean")
        if not isinstance(self.settings, Mapping) or set(self.settings) != {
            "project", "checks", "artifacts", "release"
        }:
            raise ValueError("settings must contain project, checks, artifacts and release")
        object.__setattr__(self, "settings", _freeze_json(self.settings))

    @classmethod
    def from_dict(cls, config: Mapping) -> PolicyV1:
        config = dict(config)
        schema_version = config.pop("schema_version")
        policy = config.pop("policy")
        if not isinstance(policy, Mapping) or set(policy) != {
            "profile", "extra_required_gates", "warnings_as_errors"
        }:
            raise ValueError("invalid v1 policy selector")
        return cls(settings=config, schema_version=schema_version, **policy)

    def to_dict(self) -> dict:
        return {
            "schema_version": self.schema_version,
            "policy": {
                "profile": self.profile.value,
                "extra_required_gates": _project_json(self.extra_required_gates),
                "warnings_as_errors": self.warnings_as_errors,
            },
            **_project_json(self.settings),
        }


@dataclass(frozen=True, slots=True)
class GateResultV1:
    gate_id: GateId
    rule_revision: str
    subject_sha256: str
    status: GateStatus
    required: bool
    evidence_sha256: tuple[str, ...]
    reason_code: str
    summary: str
    schema_version: str = "pkgflight-gate/v1"

    def __post_init__(self) -> None:
        _require_version(self.schema_version, "pkgflight-gate/v1")
        object.__setattr__(self, "gate_id", GateId(self.gate_id))
        object.__setattr__(self, "status", GateStatus(self.status))
        object.__setattr__(self, "evidence_sha256", _unique_tuple(self.evidence_sha256, require_digest))
        require_digest(self.subject_sha256)
        if type(self.required) is not bool:
            raise ValueError("required must be Boolean")
        if not all(isinstance(value, str) and value for value in (self.rule_revision, self.reason_code)):
            raise ValueError("rule revision and reason code are required")
        if not isinstance(self.summary, str) or len(self.summary) > 1000:
            raise ValueError("gate summary must be text up to 1000 characters")

    def to_dict(self) -> dict:
        return {field.name: _project_json(getattr(self, field.name)) for field in fields(self)}


@dataclass(frozen=True, slots=True)
class QualificationDecisionV1:
    status: DecisionStatus
    required_gates: tuple[GateId, ...]
    reasons: tuple[str, ...] = ()
    schema_version: str = "pkgflight-decision/v1"

    def __post_init__(self) -> None:
        _require_version(self.schema_version, "pkgflight-decision/v1")
        object.__setattr__(self, "status", DecisionStatus(self.status))
        object.__setattr__(self, "required_gates", _unique_tuple(self.required_gates, GateId))
        if not isinstance(self.reasons, (list, tuple)) or not all(
            isinstance(reason, str) and reason for reason in self.reasons
        ):
            raise ValueError("decision reasons must be nonempty strings")
        if self.status == DecisionStatus.QUALIFIED and (self.reasons or not self.required_gates):
            raise ValueError("qualification requires at least one gate and no blocking reason")
        object.__setattr__(self, "reasons", tuple(self.reasons))

    def to_dict(self) -> dict:
        return {field.name: _project_json(getattr(self, field.name)) for field in fields(self)}


@dataclass(frozen=True, slots=True)
class CandidateV1:
    """Candidate data. Construction verifies value types, not file integrity."""

    candidate_id: str
    subject: Mapping
    schema_version: str = "pkgflight-candidate/v1"

    def __post_init__(self) -> None:
        _require_version(self.schema_version, "pkgflight-candidate/v1")
        require_digest(self.candidate_id)
        if not isinstance(self.subject, Mapping) or set(self.subject) != {
            "source", "policy", "build", "distribution", "artifacts", "gates"
        }:
            raise ValueError("invalid v1 candidate subject")
        gates = tuple(GateResultV1(**result) for result in self.subject["gates"])
        _unique_tuple(tuple(result.gate_id for result in gates), GateId)
        object.__setattr__(self, "subject", _freeze_json(self.subject))

    def to_dict(self) -> dict:
        return {
            "schema_version": self.schema_version,
            "candidate_id": self.candidate_id,
            "subject": _project_json(self.subject),
        }


class CandidateState(StrEnum):
    DISCOVERED = "DISCOVERED"
    INSPECTED = "INSPECTED"
    SOURCE_QUALIFIED = "SOURCE_QUALIFIED"
    BUILT = "BUILT"
    ARTIFACTS_QUALIFIED = "ARTIFACTS_QUALIFIED"
    CANDIDATE_SEALED = "CANDIDATE_SEALED"
    STAGED_UPLOAD_OBSERVED = "STAGED_UPLOAD_OBSERVED"
    STAGED_DIGEST_VERIFIED = "STAGED_DIGEST_VERIFIED"
    AWAITING_HUMAN_APPROVAL = "AWAITING_HUMAN_APPROVAL"
    PRODUCTION_UPLOAD_OBSERVED = "PRODUCTION_UPLOAD_OBSERVED"
    PRODUCTION_DIGEST_VERIFIED = "PRODUCTION_DIGEST_VERIFIED"
    RECONCILED = "RECONCILED"
    BLOCKED = "BLOCKED"
    INCOMPLETE = "INCOMPLETE"


_PROGRESS = tuple(CandidateState)[:-2]
_SUCCESSORS = MappingProxyType(dict(zip(_PROGRESS[:-1], _PROGRESS[1:], strict=True)))


@dataclass(frozen=True, slots=True)
class StateTransitionV1:
    previous: CandidateState
    next: CandidateState

    def __post_init__(self) -> None:
        previous = CandidateState(self.previous)
        next_state = CandidateState(self.next)
        if previous not in _SUCCESSORS or next_state not in {
            _SUCCESSORS[previous], CandidateState.BLOCKED, CandidateState.INCOMPLETE
        }:
            raise ValueError(f"invalid candidate transition: {previous} -> {next_state}")
        object.__setattr__(self, "previous", previous)
        object.__setattr__(self, "next", next_state)
