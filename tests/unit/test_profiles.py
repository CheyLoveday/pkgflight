from dataclasses import replace
from pathlib import Path

import pytest

from pkgflight.adapters.runner import CommandObservation, run_check
from pkgflight.config import QualificationStage, load_policy
from pkgflight.gates.evaluate import GateReason
from pkgflight.gates.profiles import assess_commands, plan_profile
from pkgflight.types import GateId, GateStatus, InventoryV1, PkgFlightError, PolicyV1


FIXTURE = Path(__file__).resolve().parents[1] / "fixtures/good-pure/pkgflight.toml"


def reviewed_policy(*, warnings_as_errors=False, with_commands=True):
    config = load_policy(FIXTURE.read_bytes().replace(b"inspection-only", b"pure-python")).to_dict()
    if with_commands:
        config["checks"]["commands"] = [
            {"id": "unit-tests", "argv": ["python", "--version"], "timeout_seconds": 5, "required": True},
            {"id": "advisory", "argv": ["python", "-c", "raise SystemExit(1)"], "timeout_seconds": 5,
             "required": False},
        ]
    config["policy"]["warnings_as_errors"] = warnings_as_errors
    return PolicyV1.from_dict(config)


def source_inventory():
    return InventoryV1(
        build_backend="setuptools.build_meta", build_requires=("setuptools==80.9.0",),
        package_layout=("src/fixture_demo",), tracked_paths=("src/fixture_demo/__init__.py",),
    )


def test_profile_switch_preserves_minima_and_disallows_inspection_execution():
    inspection = load_policy(FIXTURE.read_bytes())
    read_only = plan_profile(inspection, source_inventory())
    assert read_only.stage is QualificationStage.INSPECTION and not read_only.can_run_commands
    assert read_only.gate_ids == tuple(GateId)[:4]
    release = plan_profile(reviewed_policy(), source_inventory())
    assert release.stage is QualificationStage.SOURCE and release.can_run_commands
    assert release.gate_ids == tuple(GateId)[:5]
    with pytest.raises(PkgFlightError):
        load_policy(FIXTURE.read_bytes().replace(b"inspection-only", b"binary-extension"))


@pytest.mark.parametrize(("changes", "reason"), [
    ({"build_backend": "custom.build"}, GateReason.UNSUPPORTED_BACKEND),
    ({"backend_path": (".",)}, GateReason.UNSUPPORTED_BACKEND),
    ({"build_requires": ("setuptools @ file:///tmp/custom",)}, GateReason.UNSUPPORTED_BACKEND),
    ({"binary_extension_declared": True}, GateReason.BINARY_EXTENSION_UNSUPPORTED),
    ({"package_layout": ("fixture_demo", "src/fixture_demo")}, GateReason.UNSUPPORTED_LAYOUT),
    ({"package_layout": ()}, GateReason.UNSUPPORTED_LAYOUT),
])
def test_profiles_refuse_uncertain_backend_binary_and_layout(changes, reason):
    plan = plan_profile(reviewed_policy(), replace(source_inventory(), **changes))
    assert not plan.can_run_commands and plan.block_reason is reason
    assert assess_commands(plan, ()).gate_fact.status is GateStatus.SKIP


def test_reports_all_commands_and_applies_explicit_warning_policy(tmp_path):
    policy = reviewed_policy()
    plan = plan_profile(policy, source_inventory())
    observations = [run_check(command, tmp_path, approved=True) for command in plan.commands]
    assessment = assess_commands(plan, reversed(observations))
    assert assessment.gate_fact.status is GateStatus.PASS
    assert [record.command.command_id for record in assessment.observations] == ["advisory", "unit-tests"]
    assert [record.status for record in assessment.observations] == [GateStatus.FAIL, GateStatus.PASS]
    assert len(assessment.gate_fact.evidence_sha256) == 2
    strict = plan_profile(replace(policy, warnings_as_errors=True), source_inventory())
    assert assess_commands(strict, observations).gate_fact.status is GateStatus.WARN


def test_unrun_and_missing_pytest_commands_never_pass(tmp_path):
    plan = plan_profile(reviewed_policy(), source_inventory())
    run = run_check(plan.commands[0], tmp_path, approved=True)
    missing_optional = assess_commands(plan, (run,))
    assert missing_optional.gate_fact.status is GateStatus.SKIP
    assert missing_optional.observations[0].reason is GateReason.COMMAND_NOT_RUN
    cwd = tmp_path / "scratch"
    cwd.mkdir()
    tools = tmp_path / "empty-tools"
    tools.mkdir()
    requirement = replace(plan.commands[0], argv=("pytest", "-q"))
    pytest_plan = replace(plan, commands=(requirement,))
    unavailable = run_check(requirement, cwd, approved=True, tool_directories=(tools,))
    assert assess_commands(pytest_plan, (unavailable,)).gate_fact.reason is GateReason.EXECUTABLE_UNAVAILABLE
    empty = plan_profile(reviewed_policy(with_commands=False), source_inventory())
    assert assess_commands(empty, ()).gate_fact.reason is GateReason.NO_REQUIRED_COMMANDS


def test_duplicate_and_mismatched_command_evidence_refuses():
    plan = plan_profile(reviewed_policy(), source_inventory())
    forged = CommandObservation(replace(plan.commands[0], argv=("python", "-V")), GateStatus.PASS, GateReason.OK)
    with pytest.raises(ValueError, match="mismatched"):
        assess_commands(plan, (forged,))
    observation = CommandObservation(plan.commands[0], GateStatus.PASS, GateReason.OK)
    with pytest.raises(ValueError, match="duplicate"):
        assess_commands(plan, (observation, observation))
