import json
import re

import pytest

from pkgflight import cli, services
from pkgflight.types import ErrorCode, PkgFlightError


HELP = """usage: pkgflight [-h] [--version] COMMAND ...

Qualify pure-Python packages.

positional arguments:
  COMMAND
    inspect   inventory a repository without executing it
    doctor    check static project and policy readiness
    plan      write a reviewable gate plan
    check     run the planned source checks
    candidate
              qualify and seal a distribution candidate
    verify    verify sealed candidate evidence offline
    report    render the candidate verification status
    init      preview or apply a new project template
    adopt     plan reviewed changes to an existing project
    sync      plan an update to a pinned project template

options:
  -h, --help  show this help message and exit
  --version   show the installed version
"""


def test_cli_help_snapshot(monkeypatch, capsys):
    monkeypatch.setenv("COLUMNS", "88")
    with pytest.raises(SystemExit) as stopped:
        cli.main(["--help"])
    assert stopped.value.code == 0
    output = capsys.readouterr()
    def normalize(text):
        # argparse 3.13 changed spacing and whether the longest name gets its own line.
        unwrapped = re.sub(r"\n {10,}(\S)", r" \1", text)
        return [" ".join(line.split()) for line in unwrapped.splitlines()]

    assert normalize(output.out) == normalize(HELP)
    assert output.err == ""


def test_unimplemented_json_error_envelope(capsys):
    assert cli.main(["verify", "--candidate", ".", "--format", "json"]) == 4
    output = capsys.readouterr()
    assert json.loads(output.out) == {
        "schema_version": "pkgflight-cli-error/v1",
        "exit_code": 4,
        "error": {
            "code": "NOT_IMPLEMENTED", "message": "verify is not available yet.",
            "gate_id": None, "candidate_id": None, "hint": None,
        },
    }
    assert output.err == "NOT_IMPLEMENTED: verify is not available yet.\n"


@pytest.mark.parametrize("args", [
    ["doctor", "--repo", ".", "--format", "json", "--unknown"],
    ["unknown", "--format=json"],
    ["doctor", "--rep", ".", "--format=json"],
    ["inspect", "--repo", ".", "--format", "json", "--replace-output"],
])
def test_invalid_cli_is_exit_three_and_json_remains_parseable(args, capsys):
    assert cli.main(args) == 3
    output = capsys.readouterr()
    assert json.loads(output.out)["error"]["code"] == "ARGUMENT_INVALID"
    assert output.err.startswith("ARGUMENT_INVALID:")


def test_unwritable_existing_and_source_output_refusals(tmp_path, capsys):
    source = tmp_path / "source"
    source.mkdir()
    output = tmp_path / "report.json"
    output.write_text("keep")
    cli_args = ["inspect", "--repo", str(source), "--format=json", "--output"]
    cases = (
        ([str(output)], 2),
        ([str(output / "child")], 4),
        ([str(source / "pyproject.toml"), "--replace-output"], 6),
    )
    for arguments, expected in cases:
        assert cli.main(cli_args + arguments) == expected
        assert json.loads(capsys.readouterr().out)["exit_code"] == expected
    assert output.read_text() == "keep"
    assert list(source.iterdir()) == []


@pytest.mark.parametrize(("code", "status"), [
    (ErrorCode.POLICY_BLOCKED, 2),
    (ErrorCode.CONFIG_INVALID, 3),
    (ErrorCode.BUILD_FAILED, 4),
    (ErrorCode.EVIDENCE_INVALID, 5),
    (ErrorCode.AUTHORITY_MISSING, 6),
])
def test_typed_service_errors_map_to_stable_exit_codes(monkeypatch, capsys, code, status):
    def refuse(_):
        raise PkgFlightError(code, "test refusal")

    monkeypatch.setattr(services, "doctor", refuse)
    assert cli.main(["doctor", "--repo", ".", "--format=json"]) == status
    output = capsys.readouterr()
    assert json.loads(output.out)["error"]["code"] == code
    assert output.err.startswith(code)


def test_cli_serializes_success_and_refuses_stray_or_invalid_json(monkeypatch, capsys):
    document = {"schema_version": "pkgflight-test/v1", "status": "ok"}
    monkeypatch.setattr(services, "doctor", lambda _: services.CommandResult("ok", document))
    command = ["doctor", "--repo", ".", "--format=json"]
    assert cli.main(command) == 0
    assert json.loads(capsys.readouterr().out) == document

    def emits_stdout(_):
        print("stray progress")
        return services.CommandResult("ok", document)

    def invalid_json(_):
        return services.CommandResult("ok", {"status": float("nan")})

    for handler in (emits_stdout, invalid_json):
        monkeypatch.setattr(services, "doctor", handler)
        assert cli.main(command) == 4
        output = capsys.readouterr()
        assert json.loads(output.out)["error"]["code"] == "EXECUTION_FAILED"
        assert "stray progress" not in output.out + output.err


def test_template_preview_and_apply_digest(monkeypatch, tmp_path, capsys):
    seen = []

    def template(args):
        seen.append((args.dry_run, args.apply))
        return services.CommandResult("ok", {})

    monkeypatch.setattr(services, "template_command", template)
    destination = tmp_path / "preview"
    command = ["init", "--template", "fixed-ref", "--destination", str(destination)]
    digest = "sha256:" + "a" * 64
    assert cli.main(command) == 0
    assert cli.main(command + ["--dry-run"]) == 0
    assert cli.main(command + ["--apply", "--plan-digest", digest]) == 0
    assert cli.main(command + ["--apply"]) == 3
    assert cli.main(command + ["--apply", "--dry-run", "--plan-digest", digest]) == 3
    assert cli.main(command + ["--plan-digest", digest]) == 3
    assert seen == [(True, False), (True, False), (False, True)]
    assert not destination.exists()
    assert "ARGUMENT_INVALID" in capsys.readouterr().err
