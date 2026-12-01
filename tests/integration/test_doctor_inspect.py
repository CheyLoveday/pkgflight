import json
import subprocess

import pytest

from pkgflight.cli import main


@pytest.fixture
def tagged_project(fixture_repo):
    root = fixture_repo()
    subprocess.run(["git", "-C", str(root), "tag", "v0.2.0"], check=True, timeout=15)
    return root


def test_doctor_json_is_deterministic_and_static(tagged_project, tmp_path, monkeypatch, capsys):
    marker = tmp_path / "imported"
    monkeypatch.setenv("PKGFLIGHT_TEST_MARKER", str(marker))
    monkeypatch.syspath_prepend(str(tagged_project / "src"))
    command = ["doctor", "--repo", str(tagged_project), "--format=json"]
    assert main(command) == 0
    first = capsys.readouterr()
    assert main(command) == 0
    assert first == capsys.readouterr()
    document = json.loads(first.out)
    assert document["schema_version"] == "pkgflight-static-report/v1"
    assert document["status"] == "READY"
    assert document["qualification"] == "NOT_RUN"
    assert document["config"]["profile"] == "inspection-only"
    assert document["config"]["raw_sha256"].startswith("sha256:")
    assert document["config"]["resolved_sha256"].startswith("sha256:")
    assert all(item["status"] == "observed" for item in document["observations"].values())
    assert not first.err and not marker.exists()


def test_inspect_only_writes_explicit_outside_report(tagged_project, tmp_path, capsys):
    output = tmp_path / "report.json"
    command = ["inspect", "--repo", str(tagged_project), "--format=json", "--output", str(output)]
    assert main(command) == 0
    first = capsys.readouterr()
    assert output.read_text() == first.out
    assert json.loads(first.out)["observations"]["G00"]["status"] == "unknown"
    assert main(command) == 2
    assert output.read_text() == first.out
    capsys.readouterr()
    assert main(command + ["--replace-output"]) == 0
    assert output.read_text() == capsys.readouterr().out
    source_output = tagged_project / "report.json"
    assert main(command[:-1] + [str(source_output)]) == 6
    assert not source_output.exists()


def test_dirty_and_unsafe_paths_are_distinct_blockers(tagged_project, tmp_path, capsys):
    target = tmp_path / "outside.txt"
    target.write_text("unread")
    (tagged_project / "escape").symlink_to(target)
    assert main(["doctor", "--repo", str(tagged_project), "--format=json"]) == 2
    document = json.loads(capsys.readouterr().out)
    assert document["status"] == "BLOCKED"
    assert document["observations"]["G01"]["status"] == "failure"
    assert document["observations"]["G03"]["status"] == "failure"
    assert any(finding["path"] == "escape" for finding in document["findings"])
    assert target.read_text() == "unread"


def test_doctor_uses_explicit_config_and_reports_invalid_default(tagged_project, capsys):
    default = tagged_project / "pkgflight.toml"
    valid = default.read_text()
    default.write_text(valid + "\nallow_publish = true\n")
    alternate = tagged_project / "alternate.toml"
    alternate.write_text(valid)
    command = ["doctor", "--repo", str(tagged_project), "--format=json"]
    assert main(command) == 3
    report = json.loads(capsys.readouterr().out)
    assert report["observations"]["G00"]["status"] == "failure"
    assert report["findings"][-1]["code"] == "CONFIG_INVALID"
    assert main(command + ["--config", "alternate.toml"]) == 2  # Git remains dirty.
    report = json.loads(capsys.readouterr().out)
    assert report["config"]["path"] == "alternate.toml"
    assert report["observations"]["G00"]["status"] == "observed"


def test_doctor_distinguishes_config_and_source_distribution_mismatch(tagged_project, capsys):
    config = tagged_project / "pkgflight.toml"
    config.write_text(config.read_text().replace('"fixture-demo"', '"other-demo"'))
    assert main(["doctor", "--repo", str(tagged_project), "--format=json"]) == 2
    report = json.loads(capsys.readouterr().out)
    assert report["observations"]["G00"]["status"] == "observed"
    assert report["observations"]["G02"]["status"] == "failure"
    assert any("does not match" in finding["summary"] for finding in report["findings"])
