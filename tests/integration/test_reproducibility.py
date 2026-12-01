from dataclasses import replace

from pkgflight.adapters import rebuild
from pkgflight.config import load_repository_policy

from test_build import qualified_project
from test_check_report import git


EPOCH = 1_700_000_000


def test_flit_fixture_has_identical_bytes_in_independent_builds(
    fixture_repo, tmp_path, artifact_wheelhouse, monkeypatch, capsys,
):
    root = fixture_repo()
    project = root / "pyproject.toml"
    project.write_text(project.read_text()
                       .replace("setuptools==80.9.0", "flit-core==3.12.0")
                       .replace("setuptools.build_meta", "flit_core.buildapi")
                       .replace("[project]\n", '[project]\ndescription = "Deterministic synthetic fixture"\n'))
    git(root, "add", "--", "pyproject.toml")
    report = qualified_project(root, tmp_path / "plan.json")
    calls = []
    build = rebuild.build_artifacts

    def observe(*args, **kwargs):
        receipt = build(*args, **kwargs)
        calls.append(receipt)
        return receipt

    monkeypatch.setattr(rebuild, "build_artifacts", observe)
    result = rebuild.run_rebuild_experiment(root, report, artifact_wheelhouse, approved=True, source_date_epoch=EPOCH)
    assert len(calls) == 2
    assert dict(calls[0].environment)["TMPDIR"] != dict(calls[1].environment)["TMPDIR"]
    assert result.reproducible and result.result == "matching_bytes"
    assert result.environment.backend_version == "3.12.0" and result.environment.frontend_version == "1.3.0"
    assert dict(result.environment.environment)["SOURCE_DATE_EPOCH"] == str(EPOCH)
    assert {record.kind for record in result.distributions} == {"wheel", "sdist"}
    for record in result.distributions:
        assert record.first_sha256 == record.second_sha256
        assert not record.changed_members and not record.changed_archive_fields
        with capsys.disabled():
            print(f"\nW04 reproducibility {result.environment.python} {record.kind} {record.first_sha256}")
    settings = load_repository_policy(root).policy.settings["artifacts"]
    assert rebuild.compare_rebuilds(calls[0], calls[0], settings).result == "different_or_unpinned_inputs"
    changed = replace(calls[1], backend_version="3.11")
    assert not rebuild.compare_rebuilds(calls[0], changed, settings).reproducible


def test_injected_build_path_changes_exact_artifact_members(fixture_repo, tmp_path, artifact_wheelhouse):
    root = fixture_repo()
    (root / "setup.py").write_text(
        "from pathlib import Path\n"
        "from setuptools import setup\n"
        "Path('src/fixture_demo/build-path.txt').write_text(str(Path.cwd()))\n"
        "setup(package_data={'fixture_demo': ['build-path.txt']})\n"
    )
    git(root, "add", "--", "setup.py")
    report = qualified_project(root, tmp_path / "plan.json")
    result = rebuild.run_rebuild_experiment(root, report, artifact_wheelhouse, approved=True, source_date_epoch=EPOCH)
    assert not result.reproducible and result.result == "differing_bytes"
    assert result.environment.backend_version == "80.9.0"
    for record in result.distributions:
        assert record.first_sha256 != record.second_sha256
        assert any(member.path.endswith("fixture_demo/build-path.txt") and "content" in member.fields
                   for member in record.changed_members)
