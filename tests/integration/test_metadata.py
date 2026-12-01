import base64
import csv
from dataclasses import replace
import hashlib
import io
from zipfile import ZIP_DEFLATED, ZipFile

import pytest

from pkgflight.adapters.builder import ArtifactFile, build_artifacts
from pkgflight.gates.artifacts import reconcile_metadata
from pkgflight.gates.source import digest_bytes
from pkgflight.types import GateId, GateStatus

from test_build import qualified_project
from test_check_report import git


@pytest.fixture
def metadata_project(fixture_repo, tmp_path, artifact_wheelhouse):
    root = fixture_repo()
    source = root / "pyproject.toml"
    source.write_text(source.read_text().replace('version = "0.2.0"', 'version = "0.2.0rc1"')
                      .replace('[project.scripts]', '''dependencies = ["packaging>=24"]
license = "MIT"
license-files = ["LICENSE"]
classifiers = ["Typing :: Typed"]

[project.optional-dependencies]
extra = ["optional-example>=1; python_version >= '3.11'"]

[project.scripts]'''))
    (root / "LICENSE").write_text("Synthetic test license body\n")
    (root / "src/fixture_demo/py.typed").touch()
    git(root, "add", "--", "pyproject.toml", "LICENSE", "src/fixture_demo/py.typed")
    report = qualified_project(root, tmp_path / "plan.json", "0.2.0rc1")
    return root, build_artifacts(root, report, tmp_path / "artifacts", artifact_wheelhouse, approved=True)


def replace_wheel(build, target, *, metadata_change=None, remove_metadata=False):
    with ZipFile(build.wheel.path) as wheel:
        files = {name: wheel.read(name) for name in wheel.namelist()}
    record = next(name for name in files if name.endswith(".dist-info/RECORD"))
    legacy = next(name for name in files if name.endswith(".dist-info/METADATA"))
    del files[record]
    if remove_metadata:
        del files[legacy]
    elif metadata_change:
        files[legacy] = metadata_change(files[legacy])
    rows = io.StringIO(newline="")
    writer = csv.writer(rows)
    for name, data in files.items():
        checksum = base64.urlsafe_b64encode(hashlib.sha256(data).digest()).decode().rstrip("=")
        writer.writerow((name, "sha256=" + checksum, str(len(data))))
    writer.writerow((record, "", ""))
    target.parent.mkdir()
    with ZipFile(target, "w", compression=ZIP_DEFLATED) as wheel:
        for name, data in files.items():
            wheel.writestr(name, data)
        wheel.writestr(record, rows.getvalue())
    body = target.read_bytes()
    return replace(build, wheel=ArtifactFile(target, len(body), digest_bytes(body)))


def test_exact_prerelease_runtime_requirements_entry_points_and_license(metadata_project):
    root, build = metadata_project
    result = reconcile_metadata(root, build)
    assert result.issues == ()
    assert result.passed
    assert result.wheel.raw_name == "fixture-demo"
    assert result.wheel.raw_version == result.sdist.version == "0.2.0rc1"
    assert result.wheel.requires_python == ">=3.11"
    assert "packaging>=24" in result.wheel.requirements
    assert result.wheel.extras == result.sdist.extras == ("extra",)
    assert result.sdist.license_expression == "MIT" and result.wheel.license_files == ("LICENSE",)
    assert result.wheel.typed and result.sdist.typed
    assert result.entry_points == (("console_scripts", "fixture-demo", "fixture_demo:main"),)
    assert all(fact.status is GateStatus.PASS for fact in result.facts().values())


def test_changed_metadata_is_refused_even_with_a_valid_record(metadata_project, tmp_path):
    root, build = metadata_project
    modified = replace_wheel(build, tmp_path / "modified" / build.wheel.path.name,
                             metadata_change=lambda body: body.replace(b"Version: 0.2.0rc1", b"Version: 0.2.0rc2")
                             .replace(b"Requires-Python: >=3.11", b"Requires-Python: >=3.12")
                             .replace(b"Requires-Dist: packaging>=24", b"Requires-Dist: packaging>=25"))
    result = reconcile_metadata(root, modified)
    assert result.archives[0].passed
    codes = {issue.code for issue in result.issues}
    assert {"version_mismatch", "version_tag_mismatch", "unsupported_python", "requirements_mismatch"} <= codes
    assert result.facts()[GateId.G02].status is GateStatus.FAIL
    assert result.facts()[GateId.G07].status is GateStatus.FAIL


def test_missing_metadata_or_false_wheel_tag_refuse(metadata_project, tmp_path):
    root, build = metadata_project
    missing = replace_wheel(build, tmp_path / "missing" / build.wheel.path.name, remove_metadata=True)
    assert any(issue.code == "metadata_missing_or_invalid" for issue in reconcile_metadata(root, missing).issues)
    false_tag = replace_wheel(build, tmp_path / "wrong-tag" / build.wheel.path.name.replace("py3", "cp311"))
    assert any(issue.code == "invalid_wheel_tag" for issue in reconcile_metadata(root, false_tag).issues)
