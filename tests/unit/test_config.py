import hashlib
from importlib.resources import files
import json
from pathlib import Path

from jsonschema import Draft202012Validator
import pytest

from pkgflight.config import (
    MAX_CONFIG_BYTES,
    QualificationStage,
    load_policy,
    load_repository_policy,
    required_gates,
    resolved_policy_bytes,
)
from pkgflight.types import ErrorCode, GateId, PkgFlightError, PolicyProfile


BUNDLE = Path(__file__).resolve().parents[2] / "docs/design/PkgFlight_Dev_Bundle_20261104"
SAMPLE = (BUNDLE / "examples/pkgflight.toml").read_bytes()


def test_shipped_schema_matches_archive_and_canonical_config(tmp_path):
    name = "pkgflight-config-v1.schema.json"
    archived_schema = (BUNDLE / "contracts" / name).read_bytes()
    assert archived_schema == files("pkgflight").joinpath("contracts", name).read_bytes()
    validator = Draft202012Validator(json.loads(archived_schema))
    policy = load_policy(SAMPLE)
    assert policy == load_policy(SAMPLE)
    assert policy.profile is PolicyProfile.PURE_PYTHON
    validator.validate(policy.to_dict())

    path = tmp_path / "pkgflight.toml"
    path.write_bytes(SAMPLE)
    first = load_repository_policy(tmp_path)
    assert first.raw_sha256 == f"sha256:{hashlib.sha256(SAMPLE).hexdigest()}"
    assert first.resolved_sha256 == f"sha256:{hashlib.sha256(resolved_policy_bytes(policy)).hexdigest()}"
    path.write_bytes(b"# same policy\n" + SAMPLE)
    formatted = load_repository_policy(tmp_path)
    assert formatted.raw_sha256 != first.raw_sha256
    assert formatted.resolved_sha256 == first.resolved_sha256
    path.write_bytes(SAMPLE.replace(b"timeout_seconds = 600", b"timeout_seconds = 601"))
    edited = load_repository_policy(tmp_path)
    assert edited.resolved_sha256 != first.resolved_sha256


def test_phase_minima_and_inspection_only_refusal():
    policy = load_policy(SAMPLE.replace(b"warnings_as_errors = true", b"warnings_as_errors = false"))
    expected = (4, 5, 13, 14, 16)
    for stage, count in zip(QualificationStage, expected, strict=True):
        assert required_gates(policy, stage) == tuple(GateId)[:count]
    inspection = load_policy(SAMPLE.replace(b"pure-python", b"inspection-only"))
    assert required_gates(inspection, QualificationStage.INSPECTION) == tuple(GateId)[:4]
    for stage in tuple(QualificationStage)[1:]:
        with pytest.raises(PkgFlightError) as refused:
            required_gates(inspection, stage)
        assert refused.value.code is ErrorCode.POLICY_BLOCKED


@pytest.mark.parametrize("raw", (
    SAMPLE.replace(b"pkgflight-config/v1", b"pkgflight-config/v2"),
    SAMPLE + b"\nallow_publish = true\n",
    SAMPLE.replace(b"require_human_approval = true", b"require_human_approval = false"),
    SAMPLE.replace(b"warnings_as_errors = true", b'optional_gates = ["G01", "G14"]'),
    SAMPLE.replace(b"extra_required_gates = []", b'extra_required_gates = ["G99"]'),
    SAMPLE.replace(b"pure-python", b"inspection-only").replace(
        b"extra_required_gates = []", b'extra_required_gates = ["G14"]'
    ),
    SAMPLE.replace(b'id = "static-check"', b'id = "unit-tests"'),
    SAMPLE.replace(b'id = "unit-tests"', br'id = "unit-tests\n"'),
    SAMPLE.replace(b'"3.11"', br'"3.11\n"'),
    SAMPLE.replace(b'argv = ["python", "-m", "pytest", "-q"]', b"argv = []"),
    SAMPLE.replace(b"timeout_seconds = 600", b"timeout_seconds = 600.0"),
    SAMPLE.replace(b"timeout_seconds = 600", b"timeout_seconds = 3601"),
    SAMPLE.replace(b"examplepkg/__init__.py", b"examplepkg/../escape"),
    SAMPLE.replace(b'import_targets = ["examplepkg"]', b'import_targets = ["examplepkg/sideeffect"]'),
    b" " * (MAX_CONFIG_BYTES + 1),
))
def test_invalid_config_cannot_weaken_policy(raw):
    with pytest.raises(PkgFlightError) as refused:
        load_policy(raw)
    assert refused.value.code is ErrorCode.CONFIG_INVALID


def test_explicit_config_has_precedence_and_cannot_leave_root(tmp_path):
    root = tmp_path / "project"
    root.mkdir()
    explicit = root / "policy.toml"
    explicit.write_bytes(SAMPLE)
    (root / "pkgflight.toml").write_bytes(b"invalid default")
    assert load_repository_policy(root, Path("policy.toml")).config_path == "policy.toml"
    assert load_repository_policy(root, explicit).config_path == "policy.toml"
    outside = tmp_path / "outside"
    outside.write_bytes(SAMPLE)
    (root / "link").symlink_to(outside)
    for invalid in (None, outside, Path("../outside"), Path("link"), Path(".git/config")):
        with pytest.raises(PkgFlightError) as refused:
            load_repository_policy(root, invalid)
        assert refused.value.code is ErrorCode.CONFIG_INVALID


def test_policy_does_not_use_config_from_working_directory(tmp_path, monkeypatch):
    (tmp_path / "pkgflight.toml").write_bytes(SAMPLE)
    repository = tmp_path / "repository"
    repository.mkdir()
    monkeypatch.chdir(tmp_path)
    with pytest.raises(PkgFlightError, match="selected repository config is missing"):
        load_repository_policy(repository)
