import json
import os
import signal
from time import sleep

import pytest

from pkgflight.adapters.runner import CheckCommand, run_check
from pkgflight.gates.evaluate import GateReason
from pkgflight.types import GateStatus


def python_check(source, *arguments, timeout=5):
    return CheckCommand("unit-tests", ("python", "-c", source, *arguments), timeout, True)


def test_exit_status_and_exact_command_receipt(tmp_path):
    command = python_check("print('passed')")
    observed = run_check(command, tmp_path, approved=True)
    assert observed.status is GateStatus.PASS and observed.exit_code == 0
    assert observed.stdout == "passed\n"
    receipt = json.loads(observed.evidence_bytes())
    assert receipt["command_id"] == "unit-tests" and receipt["argv_sha256"] == command.argv_sha256
    assert receipt["stdout_sha256"].startswith("sha256:")
    assert "duration_ms" not in receipt and observed.gate_fact().evidence_sha256
    failure = run_check(python_check("print('passed'); raise SystemExit(7)"), tmp_path, approved=True)
    assert failure.status is GateStatus.FAIL and failure.exit_code == 7
    assert failure.to_dict()["command_id"] == "unit-tests"


def test_unapproved_literal_shell_data_and_untrusted_path(tmp_path, monkeypatch):
    marker = tmp_path / "attempt"
    untrusted = tmp_path / "python"
    untrusted.write_text(f'#!/bin/sh\ntouch "{marker}"\n')
    untrusted.chmod(0o755)
    monkeypatch.setenv("PATH", f"{tmp_path}{os.pathsep}{os.defpath}")
    command = python_check("import sys; print(sys.argv[1])", f";touch {marker}")
    denied = run_check(command, tmp_path, approved=False)
    assert denied.status is GateStatus.SKIP and denied.reason is GateReason.COMMAND_NOT_APPROVED
    observed = run_check(command, tmp_path, approved=True)
    assert observed.status is GateStatus.PASS and observed.stdout == f";touch {marker}\n"
    shell = CheckCommand("unit-tests", ("sh", "-c", "false"), 5, True)
    assert run_check(shell, tmp_path, approved=True).reason is GateReason.EXECUTABLE_UNAVAILABLE
    assert not marker.exists()
    with pytest.raises(ValueError, match="trusted tools"):
        run_check(command, tmp_path, approved=True, tool_directories=(tmp_path,))


def test_missing_tool_and_signal_are_explicit(tmp_path):
    missing = CheckCommand("unit-tests", ("pkgflight-absent-test-executable", "--version"), 5, True)
    assert run_check(missing, tmp_path, approved=True).reason is GateReason.EXECUTABLE_UNAVAILABLE
    terminated = run_check(
        python_check("import os,signal; os.kill(os.getpid(), signal.SIGTERM)"), tmp_path, approved=True,
    )
    assert terminated.status is GateStatus.ERROR and terminated.reason is GateReason.COMMAND_SIGNAL
    assert terminated.signal_number == signal.SIGTERM and terminated.exit_code is None


@pytest.mark.parametrize("stream", ("stdout", "stderr"))
def test_output_cap_discards_incomplete_logs(tmp_path, stream):
    command = python_check(f"import sys; sys.{stream}.write('a' * 300000); sys.{stream}.flush()")
    observation = run_check(command, tmp_path, approved=True, max_output_bytes=256)
    assert observation.status is GateStatus.ERROR and observation.reason is GateReason.OUTPUT_LIMIT
    assert observation.truncated_stream == stream
    assert observation.stdout == observation.stderr == ""


def test_timeout_kills_subprocess_group_and_discards_partial_logs(tmp_path):
    marker = tmp_path / "child-survived"
    command = python_check(
        "import subprocess,sys,time;"
        "subprocess.Popen([sys.executable,'-c',"
        "'from pathlib import Path; import sys,time; time.sleep(1.6); Path(sys.argv[1]).touch()',sys.argv[1]]);"
        "print('partial',flush=True); time.sleep(12)",
        str(marker), timeout=1,
    )
    observation = run_check(command, tmp_path, approved=True)
    assert observation.reason is GateReason.COMMAND_TIMEOUT and observation.stdout == ""
    assert observation.duration_ms < 4000
    sleep(0.85)
    assert not marker.exists()


@pytest.mark.parametrize("status", (0, 7))
def test_normal_completion_cleans_background_child_without_losing_exit_status(tmp_path, status):
    marker = tmp_path / "child-survived"
    child = "from pathlib import Path; import sys,time; time.sleep(0.45); Path(sys.argv[1]).touch()"
    command = python_check(
        "import subprocess,sys;"
        "subprocess.Popen([sys.executable,'-c',sys.argv[1],sys.argv[2]],"
        "stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL);"
        "raise SystemExit(int(sys.argv[3]))",
        child, str(marker), str(status),
    )
    observation = run_check(command, tmp_path, approved=True)
    assert observation.exit_code == status
    assert observation.status is (GateStatus.PASS if status == 0 else GateStatus.FAIL)
    sleep(0.65)
    assert not marker.exists()


def test_private_environment_is_not_inherited_and_output_is_redacted(tmp_path, monkeypatch):
    canary = "s3cr3t-fixture-canary"
    monkeypatch.setenv("PKGFLIGHT_CANARY_SECRET", canary)
    command = python_check(
        "import os,sys; print(os.getenv('PKGFLIGHT_CANARY_SECRET')); "
        "print(sys.argv[1]); print(sys.argv[1], file=sys.stderr)",
        canary,
    )
    observed = run_check(command, tmp_path, approved=True)
    assert observed.stdout == "None\n[REDACTED]\n"
    assert observed.stderr == "[REDACTED]\n"
    assert canary not in observed.evidence_bytes().decode()
    with pytest.raises(ValueError, match="protected key"):
        run_check(command, tmp_path, approved=True, allow_env=("PKGFLIGHT_CANARY_SECRET",))
