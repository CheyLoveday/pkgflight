"""Validate versioned evidence using only the installed v1 schemas."""

from copy import deepcopy
from functools import cache
from importlib.resources import files
import re

from jsonschema import Draft202012Validator, ValidationError
from referencing import Registry, Resource

from ..paths import relative_parts, validate_paths
from ..types import GateResultV1, require_digest
from .canonical import EvidenceError, canonical_bytes, read_json


CONFIG = "pkgflight-config/v1"
CONFIG_11 = "pkgflight-config/v1.1"
GATE = "pkgflight-gate/v1"
CANDIDATE = "pkgflight-candidate/v1"
PUBLICATION = "pkgflight-publication/v1"
_SCHEMAS = {
    CONFIG: "pkgflight-config-v1.schema.json",
    GATE: "gate-result-v1.schema.json",
    CANDIDATE: "candidate-v1.schema.json",
    PUBLICATION: "publication-v1.schema.json",
}


@cache
def _validators():
    root = files("pkgflight").joinpath("contracts")
    schemas = {version: read_json(root.joinpath(name).read_bytes()) for version, name in _SCHEMAS.items()}
    # The original schema and its canonical bytes remain frozen. The only
    # structural change for opt-in 1.1 policies is the additional Python cell.
    revised = deepcopy(schemas[CONFIG])
    revised["$id"] = revised["$id"].replace("-v1.schema", "-v1.1.schema")
    revised["properties"]["schema_version"]["const"] = CONFIG_11
    cells = revised["properties"]["project"]["properties"]["supported_python"]
    cells["items"]["pattern"] = r"^3\.(11|12|13|14)$"
    schemas[CONFIG_11] = revised
    registry = Registry().with_resources((schema["$id"], Resource.from_contents(schema))
                                         for schema in schemas.values())
    for schema in schemas.values():
        Draft202012Validator.check_schema(schema)
    return {version: Draft202012Validator(schema, registry=registry) for version, schema in schemas.items()}


def _artifact_paths(artifacts: list[dict]) -> None:
    order = [(item["role"], item["filename"]) for item in artifacts]
    if [role for role, _ in order] != ["sdist", "wheel"]:
        raise EvidenceError("artifact_roles", "$.subject.artifacts")
    try:
        validate_paths(item["path"] for item in artifacts)
        for item in artifacts:
            name = item["filename"]
            if len(relative_parts(name)) != 1 or item["path"] != f"artifacts/{name}":
                raise ValueError
            require_digest(item["sha256"])
    except ValueError as error:
        raise EvidenceError("artifact_paths", "$.subject.artifacts") from error


def _candidate(document: dict) -> None:
    subject = document["subject"]
    gates = subject["gates"]
    order = [gate["gate_id"] for gate in gates]
    if order != sorted(set(order)):
        raise EvidenceError("gate_order_or_duplicates", "$.subject.gates")
    for index, gate in enumerate(gates):
        try:
            GateResultV1(**gate)
        except ValueError as error:
            raise EvidenceError("invalid_gate", f"$.subject.gates[{index}]") from error
    _artifact_paths(subject["artifacts"])
    try:
        require_digest(document["candidate_id"])
        require_digest(subject["source"]["source_tree_sha256"])
        require_digest(subject["policy"]["config_sha256"])
        require_digest(subject["policy"]["resolved_sha256"])
        require_digest(subject["build"]["environment_sha256"])
        if not re.fullmatch(r"[0-9a-f]{40}", subject["source"]["commit"]):
            raise ValueError
    except ValueError as error:
        raise EvidenceError("invalid_identity_digest", "$.subject") from error


def validate_document(document: dict, version: str) -> None:
    canonical_bytes(document)
    if version not in _validators() or document.get("schema_version") != version:
        raise EvidenceError("unsupported_schema_version", "$.schema_version")
    try:
        _validators()[version].validate(document)
    except ValidationError as error:
        path = "$" + "".join(f"[{part}]" if type(part) is int else f".{part}" for part in error.absolute_path)
        raise EvidenceError("schema_violation", path) from error
    if version == CANDIDATE:
        _candidate(document)
    elif version == GATE:
        try:
            GateResultV1(**document)
        except ValueError as error:
            raise EvidenceError("invalid_gate") from error
    elif version == PUBLICATION:
        try:
            require_digest(document["candidate_id"])
            validate_paths(item["filename"] for item in document["artifacts"])
            for item in document["artifacts"]:
                if len(relative_parts(item["filename"])) != 1:
                    raise ValueError
                require_digest(item["sha256"])
        except ValueError as error:
            raise EvidenceError("invalid_publication_artifact", "$.artifacts") from error


def read_document(payload: bytes, version: str, *, require_canonical: bool = False) -> dict:
    document = read_json(payload, require_canonical=require_canonical)
    validate_document(document, version)
    return document
