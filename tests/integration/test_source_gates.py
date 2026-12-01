import hashlib
import json
from pathlib import Path
import subprocess

import pytest

from pkgflight.config import QualificationStage, load_repository_policy
from pkgflight.gates.evaluate import GateReason, evaluate_gates, summarise
from pkgflight.gates.source import SOURCE_PYTHON_MATRIX, assess_source
from pkgflight.inventory import inspect_project
from pkgflight.types import DecisionStatus, GateId, GateStatus


def git(root, *arguments):
    return subprocess.check_output(
        ["git", "-C", str(root), *arguments], text=True, timeout=15,
    ).strip()


def record(root):
    git(root, "add", "--", ".")
    git(root, "-c", "user.name=Fixture", "-c", "user.email=fixture@example.invalid",
        "commit", "-m", "reviewed fixture")


def assess(project):
    return assess_source(inspect_project(project), load_repository_policy(project))


def test_clean_prerelease_yields_stable_evidence(fixture_repo, tmp_path, monkeypatch):
    project = fixture_repo()
    metadata = project / "pyproject.toml"
    metadata.write_text(metadata.read_text().replace('"0.2.0"', '"0.2.0rc1"'))
    record(project)
    git(project, "tag", "v0.2.0rc1")
    marker = tmp_path / "executed"
    monkeypatch.setenv("PKGFLIGHT_TEST_MARKER", str(marker))
    monkeypatch.syspath_prepend(str(project / "src"))
    first = assess(project)
    assert first == assess(project)
    assert not marker.exists()
    assert list(first.facts()) == list(GateId)[:4]
    for gate in list(GateId)[1:4]:
        evidence = first.evidence[int(gate.value[1:])]
        assert evidence.fact.status is GateStatus.PASS
        assert evidence.fact.evidence_sha256 == ("sha256:" + hashlib.sha256(evidence.content).hexdigest(),)
        assert json.loads(evidence.content)["subject_sha256"] == first.subject_sha256
    policy = load_repository_policy(project).policy
    results = evaluate_gates(policy, first.facts(), subject_sha256=first.subject_sha256,
                             stage=QualificationStage.INSPECTION)
    assert summarise(results, policy, subject_sha256=first.subject_sha256,
                     stage=QualificationStage.INSPECTION).status is DecisionStatus.QUALIFIED


@pytest.mark.parametrize(("file", "previous", "replacement", "reason"), [
    ("pyproject.toml", '"0.2.0"', '"v0.2.0"', GateReason.RAW_VERSION_MISMATCH),
    ("pyproject.toml", '"fixture-demo"', '"Fixture_Demo"', GateReason.RAW_DISTRIBUTION_MISMATCH),
    ("pkgflight.toml", '"fixture-demo"', '"other-demo"', GateReason.DISTRIBUTION_MISMATCH),
    ("pyproject.toml", '">=3.11"', '">=3.11,<3.13"', GateReason.UNSUPPORTED_PYTHON),
    ("pyproject.toml", 'version = "0.2.0"', 'dynamic = ["version"]', GateReason.METADATA_UNRESOLVED),
])
def test_identity_refuses_reason_specific_inputs(fixture_repo, file, previous, replacement, reason):
    project = fixture_repo()
    path = project / file
    path.write_text(path.read_text().replace(previous, replacement))
    record(project)
    git(project, "tag", "v0.2.0")
    fact = assess(project).facts()[GateId.G02]
    assert fact.status is GateStatus.FAIL and fact.reason is reason


def test_moved_and_missing_tags_are_distinct(fixture_repo):
    project = fixture_repo()
    assert assess(project).facts()[GateId.G02].reason is GateReason.VERSION_TAG_MISMATCH
    git(project, "tag", "v0.2.0")
    (project / "README.md").write_text("new contents")
    record(project)
    result = assess(project).facts()
    assert result[GateId.G01].reason is GateReason.TAG_MOVED
    assert result[GateId.G02].reason is GateReason.VERSION_TAG_MISMATCH


def test_untracked_forbidden_source_and_policy_bytes_change_subject(fixture_repo):
    project = fixture_repo()
    git(project, "tag", "v0.2.0")
    first = assess(project)
    (project / ".env").write_text("fixture")
    changed = assess(project).facts()
    assert changed[GateId.G01].reason is GateReason.UNTRACKED_INPUTS
    assert changed[GateId.G03].reason is GateReason.UNSAFE_SOURCE_PATH
    policy = project / "pkgflight.toml"
    policy.write_text("# reviewed comment\n" + policy.read_text())
    assert assess(project).subject_sha256 != first.subject_sha256


def test_source_interpreter_pins_match_hosted_matrix():
    workflow = Path(__file__).resolve().parents[2] / ".github/workflows/checks.yml"
    expected = "python: [" + ", ".join(f'"{version}"' for version in SOURCE_PYTHON_MATRIX) + "]"
    assert any(line.strip() == expected for line in workflow.read_text().splitlines())


def test_unresolved_git_cannot_pass_source_path_gate(fixture_repo, tmp_path):
    project = fixture_repo()
    standalone = tmp_path / "unversioned"
    standalone.mkdir()
    for name in ("pyproject.toml", "pkgflight.toml"):
        (standalone / name).write_bytes((project / name).read_bytes())
    fact = assess(standalone).facts()[GateId.G03]
    assert fact.status is GateStatus.FAIL and fact.reason is GateReason.SOURCE_UNRESOLVED
