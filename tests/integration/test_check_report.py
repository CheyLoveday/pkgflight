from copy import deepcopy
import hashlib
import json
from pathlib import Path
import subprocess

import pytest

from pkgflight.checks import from_static
from pkgflight.cli import main
from pkgflight.config import load_repository_policy
from pkgflight.inventory import inspect_project
from pkgflight.reports import recheck_report
from pkgflight.types import DecisionStatus


def sha(data):
    return "sha256:" + hashlib.sha256(data).hexdigest()


def git(project, *args):
    subprocess.run(["git", "-C", str(project), *args], check=True, capture_output=True, timeout=15)


def create_policy(project, commands, version="0.2.0"):
    config = project / "pkgflight.toml"
    raw = config.read_text().replace("inspection-only", "pure-python")
    command_entries = []
    for name, argv, required in commands:
        command_entries.append(
            f'[[checks.commands]]\nid = "{name}"\nargv = {json.dumps(argv)}\n'
            f'timeout_seconds = 5\nrequired = {str(required).lower()}\n'
        )
    config.write_text(raw.replace("commands = []", "\n".join(command_entries)))
    git(project, "add", "--", "pkgflight.toml")
    git(project, "-c", "user.name=Fixture", "-c", "user.email=fixture@example.invalid",
        "commit", "-m", "reviewed source checks")
    git(project, "tag", f"v{version}")


@pytest.fixture
def reviewed_project(fixture_repo):
    project = fixture_repo()
    (project / ".gitattributes").write_text("pyproject.toml export-ignore\n")
    git(project, "add", "--", ".gitattributes")
    command = (
        "from pathlib import Path; p=Path('scratch-marker'); assert not p.exists(); "
        "assert Path('pyproject.toml').exists(); p.touch(); print('checked')"
    )
    create_policy(project, (
        ("unit-tests", ["python", "-c", command], True),
        ("also-check", ["python", "-c", command], True),
    ))
    return project


def make_plan(project, path, capsys):
    assert main(["plan", "--repo", str(project), "--output", str(path), "--format=json"]) == 0
    rendered = json.loads(capsys.readouterr().out)
    assert rendered["plan_sha256"] == sha(path.read_bytes())
    return rendered["plan_sha256"]


def run(project, plan, target, capsys, approval):
    args = ["check", "--repo", str(project), "--plan", str(plan), "--output", str(target), "--format=json"]
    if approval is not None:
        args += ["--plan-digest", approval]
    status = main(args)
    result = capsys.readouterr()
    return status, json.loads(result.out)


def test_reviewed_cli_checks_repeat_with_stable_evidence(reviewed_project, tmp_path, capsys):
    plan = tmp_path / "plan.json"
    approval = make_plan(reviewed_project, plan, capsys)
    assert not (reviewed_project / "scratch-marker").exists()
    first = tmp_path / "first"
    second = tmp_path / "second"
    status, document = run(reviewed_project, plan, first, capsys, approval)
    assert status == 0
    assert json.loads((first / "check.json").read_text()) == document
    status, repeated = run(reviewed_project, plan, second, capsys, approval)
    assert status == 0
    assert {k: v for k, v in document.items() if k != "observations"} == {
        k: v for k, v in repeated.items() if k != "observations"
    }
    assert not (reviewed_project / "scratch-marker").exists()
    projection = {
        key: document[key] for key in ("schema_version", "scope", "artifacts", "decision")
    } | {
        "gates": [[gate["gate_id"], gate["status"], gate["reason_code"]] for gate in document["gates"]],
        "commands": [[command["command_id"], command["status"], command["reason_code"], command["exit_code"]]
                     for command in document["commands"]],
    }
    golden = Path(__file__).resolve().parents[1] / "golden/report-v1.json"
    assert projection == json.loads(golden.read_text())
    context = from_static(reviewed_project, inspect_project(reviewed_project), load_repository_policy(reviewed_project))
    assert recheck_report(document, context.config, context.source, context.profile).status is DecisionStatus.QUALIFIED
    for field, value in (("status", "invalid"), ("subject_sha256", "sha256:" + "1" * 64)):
        mutated = deepcopy(document)
        mutated["gates"][0][field] = value
        assert recheck_report(mutated, context.config, context.source, context.profile).status is DecisionStatus.INVALID
    mutated = deepcopy(document)
    mutated["schema_version"] = "pkgflight-check-report/v2"
    assert recheck_report(mutated, context.config, context.source, context.profile).status is DecisionStatus.INVALID
    mutated = deepcopy(document)
    mutated["commands"].pop()
    assert recheck_report(mutated, context.config, context.source, context.profile).status is DecisionStatus.INCOMPLETE
    mutated = deepcopy(document)
    mutated["commands"][0]["exit_code"] = 1
    assert recheck_report(mutated, context.config, context.source, context.profile).status is DecisionStatus.INVALID


def test_plan_approval_and_changed_source_fail_before_outputs(reviewed_project, tmp_path, capsys):
    plan = tmp_path / "plan.json"
    approval = make_plan(reviewed_project, plan, capsys)
    output = tmp_path / "unapproved"
    status, report = run(reviewed_project, plan, output, capsys, None)
    assert status == 6 and report["error"]["code"] == "AUTHORITY_MISSING"
    status, report = run(reviewed_project, plan, output, capsys, "sha256:" + "4" * 64)
    assert status == 5 and report["error"]["code"] == "EVIDENCE_INVALID"
    (reviewed_project / "untracked.txt").write_text("new file")
    status, report = run(reviewed_project, plan, output, capsys, approval)
    assert status == 5 and report["error"]["code"] == "EVIDENCE_INVALID"
    assert not output.exists()


def test_unusable_output_refuses_before_executing_reviewed_command(fixture_repo, tmp_path, capsys):
    project = fixture_repo()
    marker = tmp_path / "command-ran"
    command = "from pathlib import Path; import sys; Path(sys.argv[1]).touch()"
    create_policy(project, (("unit-tests", ["python", "-c", command, str(marker)], True),))
    plan = tmp_path / "plan.json"
    approval = make_plan(project, plan, capsys)
    output = tmp_path / "existing"
    output.mkdir()
    keep = output / "keep"
    keep.write_text("unchanged")
    args = ["check", "--repo", str(project), "--plan", str(plan), "--plan-digest", approval,
            "--output", str(output), "--replace-output", "--format=json"]
    assert main(args) == 2
    assert json.loads(capsys.readouterr().out)["error"]["code"] == "POLICY_BLOCKED"
    assert not marker.exists()
    assert keep.read_text() == "unchanged"
    keep.unlink()
    assert main(args) == 0
    assert marker.exists() and (output / "check.json").is_file()


def test_doctor_lists_unrun_checks_without_running_them(reviewed_project, capsys):
    assert main(["doctor", "--repo", str(reviewed_project), "--format=json"]) == 0
    report = json.loads(capsys.readouterr().out)
    assert report["qualification"] == "NOT_RUN"
    checking = report["check_report"]
    assert checking["decision"]["status"] == "INCOMPLETE"
    assert checking["gates"][-1]["reason_code"] == "COMMAND_NOT_RUN"
    assert all(command["status"] == "skip" for command in checking["commands"])
    assert not (reviewed_project / "scratch-marker").exists()


def test_unresolved_git_paths_do_not_report_pass(reviewed_project, tmp_path, capsys):
    standalone = tmp_path / "standalone"
    standalone.mkdir()
    for filename in ("pkgflight.toml", "pyproject.toml"):
        (standalone / filename).write_bytes((reviewed_project / filename).read_bytes())
    assert main(["doctor", "--repo", str(standalone), "--format=json"]) == 2
    report = json.loads(capsys.readouterr().out)["check_report"]
    assert report["gates"][3]["reason_code"] == "SOURCE_UNRESOLVED"
    assert report["gates"][3]["status"] == "fail"


def test_check_reports_failure_and_secret_arguments_never_enter_plan(fixture_repo, tmp_path, capsys, monkeypatch):
    project = fixture_repo()
    create_policy(project, (("unit-tests", ["python", "-c", "print('fixture details'); raise SystemExit(7)"], True),))
    plan = tmp_path / "plan.json"
    approval = make_plan(project, plan, capsys)
    status, document = run(project, plan, tmp_path / "out", capsys, approval)
    assert status == 2 and document["decision"]["status"] == "BLOCKED"
    assert document["commands"][0]["exit_code"] == 7 and "fixture details" not in json.dumps(document)
    monkeypatch.setenv("RECEIPT_TEST_SECRET", "fixture details")
    refused = tmp_path / "refused.json"
    assert main(["plan", "--repo", str(project), "--output", str(refused), "--format=json"]) == 3
    assert "fixture details" not in capsys.readouterr().out
    assert not refused.exists()
