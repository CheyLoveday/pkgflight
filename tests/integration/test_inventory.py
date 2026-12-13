from pathlib import Path
import subprocess

from pkgflight.inventory import inspect_project
from pkgflight.types import ErrorCode


def git(root: Path, *args: str) -> str:
    return subprocess.check_output(["git", "-C", str(root), *args], text=True, timeout=15).strip()


def test_static_inventory_observes_metadata_and_exact_git(fixture_repo, tmp_path, monkeypatch):
    project = fixture_repo()
    git(project, "tag", "v0.2.0")
    marker = tmp_path / "imported"
    monkeypatch.setenv("PKGFLIGHT_TEST_MARKER", str(marker))
    monkeypatch.syspath_prepend(str(project / "src"))
    index = project / ".git" / "index"
    original_index = index.read_bytes(), index.stat().st_mtime_ns
    result = inspect_project(project)
    assert result.distribution == "fixture-demo"
    assert result.version == "0.2.0"
    assert result.requires_python == ">=3.11"
    assert result.build_backend == "setuptools.build_meta"
    assert result.build_requires == ("setuptools==80.9.0",)
    assert result.scripts == (("fixture-demo", "fixture_demo:main"),)
    assert result.package_layout == ("src/fixture_demo",)
    assert result.commit == result.tag_commit == git(project, "rev-parse", "HEAD")
    assert not result.findings and not result.changed_paths and not result.untracked_paths
    assert not marker.exists()
    assert (index.read_bytes(), index.stat().st_mtime_ns) == original_index


def test_distinguishes_staged_modified_deleted_and_untracked_files(fixture_repo):
    project = fixture_repo()
    git(project, "tag", "v0.2.0")
    pyproject = project / "pyproject.toml"
    pyproject.write_text(pyproject.read_text() + "\n# staged\n")
    git(project, "add", "pyproject.toml")
    (project / "src" / "fixture_demo" / "__init__.py").unlink()
    (project / "Untracked.txt").write_text("untracked")
    result = inspect_project(project)
    assert result.changed_paths == ("pyproject.toml", "src/fixture_demo/__init__.py")
    assert result.untracked_paths == ("Untracked.txt",)
    assert any(item.code is ErrorCode.SOURCE_UNRESOLVED for item in result.findings)


def test_distinguishes_missing_metadata_backend_and_dynamic_version(fixture_repo):
    project = fixture_repo()
    metadata = project / "pyproject.toml"
    metadata.write_text(
        '[project]\nname = "demo"\ndynamic = ["version"]\n'
        'requires-python = ">=3.11"\n',
        encoding="utf-8",
    )
    results = inspect_project(project)
    assert results.version is results.build_backend is None
    assert any("dynamic version" in finding.summary for finding in results.findings)
    assert any("PEP 517" in finding.summary for finding in results.findings)
    metadata.unlink()
    assert any("pyproject.toml is missing." == finding.summary for finding in inspect_project(project).findings)


def test_wrong_tag_and_bad_static_version_are_distinct(fixture_repo):
    project = fixture_repo()
    git(project, "tag", "v0.2.0")
    git(project, "-c", "user.name=Fixture", "-c", "user.email=fixture@example.invalid",
        "commit", "--allow-empty", "-m", "next")
    result = inspect_project(project)
    assert result.commit != result.tag_commit
    assert any("version tag" in finding.summary for finding in result.findings)
    broken = inspect_project(fixture_repo("broken-version"))
    assert broken.version is None
    assert any("PEP 440" in finding.summary for finding in broken.findings)


def test_git_inspection_avoids_worktree_helpers_and_filters(fixture_repo, tmp_path):
    project = fixture_repo()
    git(project, "tag", "v0.2.0")
    marker = tmp_path / "helper-ran"
    helper = tmp_path / "canary-helper"
    helper.write_text(f'#!/bin/sh\n: > "{marker}"\ncat\n', encoding="utf-8")
    helper.chmod(0o755)
    git(project, "config", "core.fsmonitor", str(helper))
    git(project, "config", "filter.fixture.clean", str(helper))
    (project / ".gitattributes").write_text("*.toml filter=fixture\n")
    source = project / "pyproject.toml"
    source.write_text(source.read_text() + "# edited\n")
    result = inspect_project(project)
    assert "pyproject.toml" in result.changed_paths
    assert not marker.exists()


def test_tracked_symlink_represents_blocking_observation(fixture_repo, tmp_path):
    project = fixture_repo()
    outside = tmp_path / "outside"
    outside.write_text("do not read")
    (project / "link").symlink_to(outside)
    git(project, "add", "link")
    result = inspect_project(project)
    assert "link" in result.tracked_paths
    assert any(item.path == "link" and "symlink" in item.summary for item in result.findings)


def test_hatch_literal_requires_one_tracked_canonical_value(fixture_repo):
    project = fixture_repo()
    source = project / "src/fixture_demo/__about__.py"
    metadata = project / "pyproject.toml"
    declaration = metadata.read_text().replace(
        "setuptools==80.9.0", "hatchling==1.31.0"
    ).replace("setuptools.build_meta", "hatchling.build").replace(
        'version = "0.2.0"', 'dynamic = ["version"]'
    ) + '\n[tool.hatch.version]\npath = "src/fixture_demo/__about__.py"\n'
    metadata.write_text(declaration)
    literal = '"""Package metadata."""\n\n__version__ = "0.2.0"\n'
    source.write_text(literal)
    assert inspect_project(project).version is None
    git(project, "add", ".")
    git(project, "-c", "user.name=Fixture", "-c", "user.email=fixture@example.invalid",
        "commit", "-m", "Hatch literal")
    git(project, "tag", "v0.2.0")
    result = inspect_project(project)
    assert result.version == result.raw_version == "0.2.0"
    assert result.commit == result.tag_commit and not result.findings
    from dataclasses import replace
    from pkgflight.config import load_repository_policy
    from pkgflight.gates.source import assess_source
    from pkgflight.types import GateId, GateStatus

    policy = load_repository_policy(project)
    assert assess_source(result, policy).facts()[GateId.G02].status is GateStatus.FAIL
    upgraded = replace(policy, policy=replace(policy.policy, schema_version="pkgflight-config/v1.1"))
    assert assess_source(result, upgraded).facts()[GateId.G02].status is GateStatus.PASS
    unrelated = replace(result, hatch_version_path="src/other/__about__.py",
                        tracked_paths=result.tracked_paths + ("src/other/__about__.py",))
    assert assess_source(unrelated, upgraded).facts()[GateId.G02].status is GateStatus.FAIL
    for value in (
        literal + literal, literal + 'raise RuntimeError()\n',
        '__version__ = some_call()', '__version__ = "00.2.0"',
        '    __version__ = "0.2.0"', 'VERSION = "0.2.0"',
    ):
        source.write_text(value)
        assert inspect_project(project).version is None
    source.write_text(literal)
    for bad in (declaration + 'source = "vcs"\n',
                declaration + 'pattern = "custom"\n',
                declaration.replace("1.31.0", "1.30.0"),
                declaration.replace("src/", "../src/")):
        metadata.write_text(bad)
        assert inspect_project(project).version is None
    metadata.write_text(declaration)
    source.unlink()
    source.symlink_to(metadata)
    assert inspect_project(project).version is None


def test_python_314_cell_is_explicit_and_bounded(fixture_repo):
    from pkgflight.config import load_policy
    from pkgflight.gates.source import SOURCE_PYTHON_MATRIX

    doc = (fixture_repo() / "pkgflight.toml").read_bytes()
    import pytest
    from pkgflight.types import PkgFlightError

    updated = doc.replace(b'"3.13"', b'"3.14"')
    with pytest.raises(PkgFlightError):
        load_policy(updated)
    policy = load_policy(updated.replace(b"pkgflight-config/v1", b"pkgflight-config/v1.1"))
    assert "3.14" in policy.settings["project"]["supported_python"]
    assert "3.14.11" in SOURCE_PYTHON_MATRIX
