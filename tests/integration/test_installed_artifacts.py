from dataclasses import replace
import io
import platform
import tarfile

import pytest

from pkgflight.adapters.builder import ArtifactFile, build_artifacts
from pkgflight.adapters.installer import InstallError, matrix_fact, verify_installs
from pkgflight.gates.artifacts import reconcile_metadata
from pkgflight.gates.source import digest_bytes
from pkgflight.types import GateId, GateStatus

from test_build import qualified_project
from test_check_report import git


def make_build(root, tmp_path, wheels):
    policy = root / "pkgflight.toml"
    policy.write_text(policy.read_text().replace(
        "pkgflight-config/v1", "pkgflight-config/v1.1"
    ).replace('["3.11", "3.12", "3.13"]', '["3.11", "3.12", "3.13", "3.14"]'))
    source = qualified_project(root, tmp_path / "plan.json")
    return build_artifacts(root, source, tmp_path / "artifacts", wheels, approved=True)


@pytest.fixture
def clean_build(fixture_repo, tmp_path, artifact_wheelhouse):
    root = fixture_repo()
    return root, make_build(root, tmp_path, artifact_wheelhouse)


def test_wheel_and_sdist_are_run_in_separate_clean_environments(clean_build, artifact_wheelhouse, monkeypatch):
    root, build = clean_build
    monkeypatch.setenv("PYTHONPATH", str(root / "src"))
    monkeypatch.setenv("PIP_INDEX_URL", "https://invalid.example/index")
    reports = verify_installs(root, build, artifact_wheelhouse, approved=True)
    assert len(reports.observations) == 2
    assert reports.python == platform.python_version()
    for artifact, observation in zip((build.wheel, build.sdist), reports.observations, strict=True):
        assert observation.passed
        assert observation.artifact_sha256 == artifact.sha256
        assert observation.installed.name == "fixture-demo" and observation.installed.version == "0.2.0"
        assert observation.installed.imports == (("fixture_demo", "fixture_demo/__init__.py"),)
        steps = {step.step: step.exit_code for step in observation.steps}
        assert steps == {"venv": 0, "install": 0, "pip_check": 0, "import": 0, "cli:fixture-demo": 0}
    assert all(fact.status is GateStatus.PASS for fact in reports.facts().values())
    cell = reports.python.rsplit(".", 1)[0]
    assert matrix_fact((cell,), build, (reports,)).status is GateStatus.PASS
    assert matrix_fact(("3.11", "3.12", "3.13"), build, (reports,)).status is GateStatus.FAIL
    assert matrix_fact((cell,), replace(build, wheel=build.sdist), (reports,)).status is GateStatus.FAIL
    for required_step in ("import", "cli:fixture-demo"):
        wheel, sdist = reports.observations
        reduced = replace(wheel, steps=tuple(step for step in wheel.steps if step.step != required_step))
        missing = replace(reports, observations=(reduced, sdist))
        assert missing.facts()[GateId.G08].status is GateStatus.FAIL
        assert matrix_fact((cell,), build, (missing,)).status is GateStatus.FAIL
    with pytest.raises(InstallError, match="install_not_approved"):
        verify_installs(root, build, artifact_wheelhouse, approved=False)


def test_hidden_dependency_cannot_be_supplied_by_source_shadowing(
    fixture_repo, tmp_path, artifact_wheelhouse, monkeypatch,
):
    root = fixture_repo()
    runtime = root / "src/fixture_demo/__init__.py"
    runtime.write_text(runtime.read_text() + "\nimport pkgflight_test_uninstalled_dependency\n")
    git(root, "add", "--", str(runtime.relative_to(root)))
    outside = tmp_path / "outside"
    outside.mkdir()
    (outside / "pkgflight_test_uninstalled_dependency.py").touch()
    monkeypatch.setenv("PYTHONPATH", str(outside))
    build = make_build(root, tmp_path, artifact_wheelhouse)
    reports = verify_installs(root, build, artifact_wheelhouse, approved=True)
    assert [record.result for record in reports.observations] == ["import_failed", "import_failed"]
    assert all(fact.status is GateStatus.FAIL for fact in reports.facts().values())


def test_failed_sdist_backend_blocks_sdist_gate(clean_build, tmp_path, artifact_wheelhouse):
    root, build = clean_build
    failed = tmp_path / build.sdist.path.name
    with tarfile.open(build.sdist.path, "r:gz") as original, tarfile.open(failed, "w:gz") as mutated:
        for member in original:
            mutated.addfile(member, original.extractfile(member) if member.isfile() else None)
        name = failed.name.removesuffix(".tar.gz")
        fixture = tarfile.TarInfo(name + "/setup.py")
        data = b"raise RuntimeError('synthetic build failure for the sdist install test')\n"
        fixture.size = len(data)
        mutated.addfile(fixture, io.BytesIO(data))
    content = failed.read_bytes()
    build = replace(build, sdist=ArtifactFile(failed, len(content), digest_bytes(content)))
    assert reconcile_metadata(root, build).passed
    reports = verify_installs(root, build, artifact_wheelhouse, approved=True)
    assert reports.facts()[GateId.G08].status is GateStatus.PASS
    assert reports.facts()[GateId.G09].status is GateStatus.FAIL
    assert reports.observations[1].result == "install_failed"


def test_missing_optional_extra_has_an_explicit_finding(fixture_repo, tmp_path, artifact_wheelhouse):
    root = fixture_repo()
    pyproject = root / "pyproject.toml"
    pyproject.write_text(pyproject.read_text().replace(
        "[project.scripts]",
        '[project.optional-dependencies]\nmissing = ["pkgflight-synthetic-unavailable-extra==0.0.1"]\n\n'
        "[project.scripts]",
    ))
    git(root, "add", "--", "pyproject.toml")
    build = make_build(root, tmp_path, artifact_wheelhouse)
    reports = verify_installs(root, build, artifact_wheelhouse, approved=True)
    assert reports.declared_extras == ("missing",)
    assert [item.result for item in reports.observations if item.extra == "missing"] == ["install_failed"] * 2
    assert all(item.passed for item in reports.observations if item.extra is None)
    cell = reports.python.rsplit(".", 1)[0]
    assert matrix_fact((cell,), build, (reports,)).status is GateStatus.FAIL
