"""Load closed, offline-validated repository policy."""

from dataclasses import dataclass
from enum import StrEnum
import hashlib
from importlib.resources import files
import json
from pathlib import Path
import tomllib
import unicodedata

from jsonschema import Draft202012Validator, ValidationError
from referencing import Registry

from .paths import UnsafePathError, read_bytes, relative_parts, validate_paths
from .types import (
    ErrorCode, GateId, PkgFlightError, PolicyProfile, PolicyV1, normalize_distribution_name,
    require_command_id,
)


CONFIG_FILE = "pkgflight.toml"
MAX_CONFIG_BYTES = 1024 * 1024
SCHEMA_NAME = "pkgflight-config-v1.schema.json"


class QualificationStage(StrEnum):
    INSPECTION = "inspection"
    SOURCE = "source"
    OFFLINE = "offline"
    STAGING = "staging"
    PRODUCTION = "production"


_LAST_GATE = {
    QualificationStage.INSPECTION: 3,
    QualificationStage.SOURCE: 4,
    QualificationStage.OFFLINE: 12,
    QualificationStage.STAGING: 13,
    QualificationStage.PRODUCTION: 15,
}


@dataclass(frozen=True, slots=True)
class LoadedPolicyV1:
    policy: PolicyV1
    raw_sha256: str
    resolved_sha256: str
    config_path: str
    distribution_spelling: str


def required_gates(policy: PolicyV1, stage: QualificationStage) -> tuple[GateId, ...]:
    stage = QualificationStage(stage)
    if policy.profile is PolicyProfile.INSPECTION_ONLY and stage is not QualificationStage.INSPECTION:
        raise PkgFlightError(ErrorCode.POLICY_BLOCKED, "The inspection-only profile cannot qualify a release.")
    return tuple(GateId)[:_LAST_GATE[stage] + 1]


def _check_strings(value) -> None:
    if isinstance(value, dict):
        for key, item in value.items():
            _check_strings(key)
            _check_strings(item)
    elif isinstance(value, list):
        for item in value:
            _check_strings(item)
    elif isinstance(value, str) and (
        "\0" in value or not unicodedata.is_normalized("NFC", value)
    ):
        raise ValueError("config text must be NFC and contain no NUL")
    elif type(value) is float:
        raise ValueError("config integers must be written as TOML integers")


def _validate_semantics(config: dict) -> None:
    _check_strings(config)
    project = config["project"]
    project["distribution"] = normalize_distribution_name(project["distribution"])
    if any(not all(part.isidentifier() for part in target.split(".")) for target in project["import_targets"]):
        raise ValueError("import targets must be dotted Python identifiers")
    if any(value not in {"3.11", "3.12", "3.13"} for value in project["supported_python"]):
        raise ValueError("unsupported Python cell")
    commands = config["checks"]["commands"]
    if len({require_command_id(command["id"]) for command in commands}) != len(commands):
        raise ValueError("check command IDs must be unique")
    artifacts = config["artifacts"]
    validate_paths(artifacts["required_files"])
    for pattern in artifacts["forbidden_globs"]:
        relative_parts(pattern)
    policy = config["policy"]
    gates = sorted(GateId(value) for value in policy["extra_required_gates"])
    if policy["profile"] == PolicyProfile.INSPECTION_ONLY and any(gate > GateId.G03 for gate in gates):
        raise ValueError("inspection-only policy cannot require execution or publication gates")
    policy["extra_required_gates"] = [gate.value for gate in gates]


def _parse_policy(raw_toml: bytes) -> tuple[PolicyV1, str]:
    if len(raw_toml) > MAX_CONFIG_BYTES:
        raise PkgFlightError(ErrorCode.CONFIG_INVALID, "Configuration exceeds its read limit.")
    schema = json.loads(files("pkgflight").joinpath("contracts", SCHEMA_NAME).read_text(encoding="utf-8"))
    validator = Draft202012Validator(schema, registry=Registry())
    try:
        config = tomllib.loads(raw_toml.decode("utf-8"))
        validator.validate(config)
        distribution_spelling = config["project"]["distribution"]
        _validate_semantics(config)
        return PolicyV1.from_dict(config), distribution_spelling
    except ValidationError as error:
        location = ".".join(map(str, error.absolute_path)) or "configuration root"
        raise PkgFlightError(ErrorCode.CONFIG_INVALID, f"Config schema violation at {location}.") from error
    except (UnicodeDecodeError, tomllib.TOMLDecodeError, RecursionError) as error:
        raise PkgFlightError(ErrorCode.CONFIG_INVALID, "Configuration is not valid UTF-8 TOML.") from error
    except (ValueError, TypeError) as error:
        raise PkgFlightError(ErrorCode.CONFIG_INVALID, str(error)) from error


def load_policy(raw_toml: bytes) -> PolicyV1:
    return _parse_policy(raw_toml)[0]


def resolved_policy_bytes(policy: PolicyV1) -> bytes:
    stages = (QualificationStage.INSPECTION,) if policy.profile is PolicyProfile.INSPECTION_ONLY else tuple(
        QualificationStage
    )
    document = {
        "schema_version": "pkgflight-resolved-policy/v1",
        "config": policy.to_dict(),
        "minimum_gates": {stage.value: [gate.value for gate in required_gates(policy, stage)] for stage in stages},
    }
    return json.dumps(document, sort_keys=True, ensure_ascii=False, separators=(",", ":"), allow_nan=False).encode(
        "utf-8"
    )


def _sha256(payload: bytes) -> str:
    return f"sha256:{hashlib.sha256(payload).hexdigest()}"


def load_repository_policy(root: Path, explicit: Path | None = None) -> LoadedPolicyV1:
    try:
        source = root.resolve(strict=True)
        candidate = explicit if explicit is not None else Path(CONFIG_FILE)
        relative = candidate.relative_to(source) if candidate.is_absolute() else candidate
        path = relative.as_posix()
        if relative_parts(path)[0].casefold() == ".git":
            raise UnsafePathError("Git internals cannot supply configuration")
        raw_toml = read_bytes(source, path, max_bytes=MAX_CONFIG_BYTES)
    except FileNotFoundError as error:
        raise PkgFlightError(ErrorCode.CONFIG_INVALID, "The selected repository config is missing.") from error
    except (OSError, RuntimeError, ValueError) as error:
        raise PkgFlightError(
            ErrorCode.CONFIG_INVALID, "The selected config must be a safe regular file inside the repository.",
        ) from error
    policy, spelling = _parse_policy(raw_toml)
    return LoadedPolicyV1(policy, _sha256(raw_toml), _sha256(resolved_policy_bytes(policy)), path, spelling)
