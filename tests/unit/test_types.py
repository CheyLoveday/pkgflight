from dataclasses import FrozenInstanceError
import json
from pathlib import Path
import tomllib

import pytest

from pkgflight.types import (
    CandidateState,
    CandidateV1,
    DecisionStatus,
    ErrorCode,
    FindingV1,
    GateId,
    GateResultV1,
    GateStatus,
    InventoryV1,
    PkgFlightError,
    PolicyProfile,
    PolicyV1,
    QualificationDecisionV1,
    StateTransitionV1,
    normalize_distribution_name,
    normalize_repo_path,
    normalize_version,
)


EXAMPLES = (
    Path(__file__).resolve().parents[2]
    / "docs" / "design" / "PkgFlight_Dev_Bundle_20261104" / "examples"
)
DIGEST = "sha256:" + "4" * 64


def test_inventory_roundtrip_and_ownership():
    paths = ["src/demo/__init__.py"]
    inventory = InventoryV1(
        distribution="Demo_Package",
        version="v1.0RC1",
        commit="b" * 40,
        scripts=[["demo", "demo:main"]],
        tracked_paths=paths,
        findings=[FindingV1(ErrorCode.SOURCE_UNRESOLVED, "Unknown tag")],
    )
    paths.append("outside.txt")
    assert inventory.distribution == "demo-package" and inventory.version == "1.0rc1"
    assert inventory.tracked_paths == ("src/demo/__init__.py",)
    assert InventoryV1(**json.loads(json.dumps(inventory.to_dict()))) == inventory


@pytest.mark.parametrize("mutation", [
    {"schema_version": "pkgflight-inventory/v2"},
    {"commit": "ab12"},
    {"detached": 1},
    {"tracked_paths": ["../outside"]},
    {"scripts": [("demo", "first:main"), ("demo", "second:main")]},
])
def test_rejects_invalid_inventory(mutation):
    with pytest.raises(ValueError):
        InventoryV1(**mutation)


def test_policy_roundtrips_config_and_freezes_nested_settings():
    config = tomllib.loads((EXAMPLES / "pkgflight.toml").read_text())
    policy = PolicyV1.from_dict(config)
    assert policy.profile == PolicyProfile.PURE_PYTHON
    assert PolicyV1.from_dict(json.loads(json.dumps(policy.to_dict()))) == policy
    assert policy.to_dict() == config
    config["release"]["require_human_approval"] = False
    assert policy.settings["release"]["require_human_approval"] is True
    with pytest.raises(TypeError):
        policy.settings["release"]["require_human_approval"] = False


@pytest.mark.parametrize(("section", "key", "value"), [
    (None, "schema_version", "pkgflight-config/v2"),
    ("policy", "profile", "publish"),
    ("policy", "extra_required_gates", ["G01", "G01"]),
    ("policy", "warnings_as_errors", 1),
    ("policy", "disable_gates", True),
    ("artifacts", "max_members", 1.2),
])
def test_invalid_policy_projection(section, key, value):
    config = tomllib.loads((EXAMPLES / "pkgflight.toml").read_text())
    (config[section] if section else config)[key] = value
    with pytest.raises(ValueError):
        PolicyV1.from_dict(config)


def test_gate_result_is_closed_and_immutable():
    result = GateResultV1("G01", "1", DIGEST, "pass", True, [DIGEST], "OK", "Source resolved")
    assert result.gate_id == GateId.G01 and result.status == GateStatus.PASS
    assert result.evidence_sha256 == (DIGEST,)
    assert GateResultV1(**json.loads(json.dumps(result.to_dict()))) == result
    with pytest.raises(FrozenInstanceError):
        result.status = GateStatus.FAIL
    for field, value in (
        ("status", "maybe"), ("gate_id", "G42"), ("subject_sha256", "abc"),
        ("schema_version", "pkgflight-gate/v2"), ("required", 1), ("evidence_sha256", [DIGEST, DIGEST]),
    ):
        with pytest.raises(ValueError):
            GateResultV1(**(result.to_dict() | {field: value}))


def test_qualification_requires_gates_and_allows_closed_refusals():
    decision = QualificationDecisionV1("BLOCKED", ["G00"], ["missing policy"])
    assert decision.status == DecisionStatus.BLOCKED
    assert QualificationDecisionV1(**json.loads(json.dumps(decision.to_dict()))) == decision
    with pytest.raises(ValueError):
        QualificationDecisionV1("QUALIFIED", ())
    with pytest.raises(ValueError):
        QualificationDecisionV1("QUALIFIED", ["G00"], ["missing policy"])


def test_candidate_from_design_sample_guards_nested_mutation():
    document = json.loads((EXAMPLES / "candidate.example.json").read_text())
    candidate = CandidateV1(**document)
    assert candidate.to_dict() == document
    assert CandidateV1(**json.loads(json.dumps(candidate.to_dict()))) == candidate
    document["subject"]["build"]["python"] = None
    assert candidate.subject["build"]["python"] is not None
    document["subject"]["build"]["python"] = 3.12
    with pytest.raises(ValueError):
        CandidateV1(**document)
    document = candidate.to_dict()
    document["subject"]["gates"][1]["gate_id"] = document["subject"]["gates"][0]["gate_id"]
    with pytest.raises(ValueError):
        CandidateV1(**document)


def test_transitions_and_errors_use_closed_values():
    transition = StateTransitionV1("DISCOVERED", "INSPECTED")
    assert transition.next is CandidateState.INSPECTED
    assert StateTransitionV1("BUILT", "INCOMPLETE").next is CandidateState.INCOMPLETE
    with pytest.raises(ValueError):
        StateTransitionV1("DISCOVERED", "CANDIDATE_SEALED")
    with pytest.raises(ValueError):
        StateTransitionV1("BLOCKED", "RECONCILED")
    error = PkgFlightError("EVIDENCE_INVALID", "wrong digest", gate_id="G12", candidate_id=DIGEST)
    assert error.code is ErrorCode.EVIDENCE_INVALID and error.gate_id is GateId.G12
    with pytest.raises(ValueError):
        PkgFlightError("UNKNOWN", "unsupported")
    with pytest.raises(ValueError):
        FindingV1("CONFIG_INVALID", "", "pkgflight.toml")


def test_pure_name_and_version_normalization():
    assert normalize_distribution_name("Demo._Package") == "demo-package"
    assert normalize_version("v1.0-rc2") == "1.0rc2"
    for function, value in ((normalize_distribution_name, "bad/name"), (normalize_version, "latest")):
        with pytest.raises(ValueError):
            function(value)
    assert normalize_repo_path("src/café.py") == "src/café.py"


@pytest.mark.parametrize("path", [
    "/etc/passwd", "src//pkg", "src/./pkg", "src/../pkg", "C:pkg", "src\\pkg", "bad\0path", "cafe\u0301",
])
def test_rejects_aliased_or_unsafe_paths(path):
    with pytest.raises(ValueError):
        normalize_repo_path(path)
