from hashlib import sha256
import tarfile
from zipfile import ZipFile

import pytest

from pkgflight.adapters import builder
from pkgflight.adapters.archives import inspect_pair
from pkgflight.checks import approve_plan, build_report, execute_plan, from_static, make_plan
from pkgflight.config import load_repository_policy
from pkgflight.inventory import inspect_project

from test_check_report import create_policy, git


def qualified_project(project, plan, version="0.2.0"):
    create_policy(project, (("unit-tests", ["python", "-c", "assert True"], True),), version)
    _, content = make_plan(project, None)
    plan.write_bytes(content)
    report = execute_plan(approve_plan(project, plan, "sha256:" + sha256(content).hexdigest()))
    assert report["decision"]["status"] == "QUALIFIED"
    return report


def test_builds_one_real_pair_from_sdist(fixture_repo, tmp_path, artifact_wheelhouse, monkeypatch):
    project = fixture_repo()
    report = qualified_project(project, tmp_path / "plan.json")
    monkeypatch.setenv("PIP_INDEX_URL", "https://invalid.example/index")
    monkeypatch.setenv("TWINE_PASSWORD", "sentinel-never-forwarded")
    calls = []
    execute = builder.run_process

    def observe(argv, cwd, env, **bounds):
        calls.append((argv, cwd, dict(env)))
        return execute(argv, cwd, env, **bounds)

    monkeypatch.setattr(builder, "run_process", observe)
    destination = tmp_path / "artifacts"
    receipt = builder.build_artifacts(project, report, destination, artifact_wheelhouse, approved=True)
    assert len(calls) == 1 and calls[0][0] == receipt.argv
    assert calls[0][1] != project and receipt.argv[1:5] == ("-I", "-m", "build", "--outdir")
    assert dict(receipt.environment) == calls[0][2]
    assert dict(receipt.environment)["PIP_NO_INDEX"] == "1"
    assert {"PIP_INDEX_URL", "PYTHONPATH", "TWINE_PASSWORD"}.isdisjoint(dict(receipt.environment))
    assert receipt.wheel_from_sdist and receipt.backend_version == "80.9.0"
    assert receipt.frontend_version == "1.3.0" and receipt.source_commit == report["source_commit"]
    assert receipt.subject_sha256 == report["subject_sha256"]
    assert len(receipt.source_tree_sha256) == 71
    assert set(destination.iterdir()) == {receipt.wheel.path, receipt.sdist.path}
    assert receipt.wheel.read() and receipt.sdist.read()
    with ZipFile(receipt.wheel.path) as wheel:
        assert "fixture_demo/__init__.py" in wheel.namelist()
    with tarfile.open(receipt.sdist.path, "r:gz") as sdist:
        assert "fixture_demo-0.2.0/src/fixture_demo/__init__.py" in sdist.getnames()
    archives = inspect_pair(receipt, load_repository_policy(project).policy.settings["artifacts"])
    assert [item.issues for item in archives] == [(), ()]
    with pytest.raises(builder.BuildError, match="output_not_new_or_safe"):
        builder.build_artifacts(project, report, destination, artifact_wheelhouse, approved=True)
    assert len(calls) == 1
    assert not (project / "dist").exists()


def test_source_change_and_missing_approval_never_start_build(fixture_repo, tmp_path, monkeypatch):
    project = fixture_repo()
    report = qualified_project(project, tmp_path / "plan.json")
    output = tmp_path / "artifacts"
    wheelhouse = tmp_path / "no-wheelhouse"
    monkeypatch.setattr(builder, "run_process", lambda *args, **kwargs: pytest.fail("build started"))
    with pytest.raises(builder.BuildError, match="build_not_approved"):
        builder.build_artifacts(project, report, output, wheelhouse, approved=False)
    (project / "src/fixture_demo/__init__.py").write_text("changed")
    with pytest.raises(builder.BuildError, match="source_unqualified_or_changed"):
        builder.build_artifacts(project, report, output, wheelhouse, approved=True)
    assert not output.exists()


def test_failing_real_backend_leaves_no_artifacts(fixture_repo, tmp_path, artifact_wheelhouse):
    project = fixture_repo()
    (project / "setup.py").write_text("raise RuntimeError('synthetic failing build backend hook')\n")
    git(project, "add", "--", "setup.py")
    report = qualified_project(project, tmp_path / "plan.json")
    destination = tmp_path / "artifacts"
    with pytest.raises(builder.BuildError, match="^build_failed$") as failure:
        builder.build_artifacts(project, report, destination, artifact_wheelhouse, approved=True)
    assert failure.value.exit_code
    assert not destination.exists()


def test_inspection_report_cannot_authorize_build(fixture_repo, tmp_path, artifact_wheelhouse, monkeypatch):
    project = fixture_repo()
    git(project, "tag", "v0.2.0")
    context = from_static(project, inspect_project(project), load_repository_policy(project))
    inspection = build_report(context)
    assert inspection["decision"]["status"] == "QUALIFIED" and inspection["scope"] == "inspection"
    monkeypatch.setattr(builder, "run_process", lambda *args, **kwargs: pytest.fail("inspection started a build"))
    with pytest.raises(builder.BuildError, match="source_unqualified_or_changed"):
        builder.build_artifacts(project, inspection, tmp_path / "artifacts", artifact_wheelhouse, approved=True)
    assert not (tmp_path / "artifacts").exists()


@pytest.mark.parametrize("files", [("first.whl",), ("first.whl", "second.tar.gz", "extra.whl")])
def test_output_requires_exactly_one_distribution_of_each_kind(tmp_path, files):
    for name in files:
        (tmp_path / name).write_bytes(b"synthetic")
    with pytest.raises(builder.BuildError, match="unexpected_build_outputs"):
        builder._built_files(tmp_path, 100)
