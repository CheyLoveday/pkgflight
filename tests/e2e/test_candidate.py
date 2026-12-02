import json
import os
from pathlib import Path
import signal
import subprocess
import sys
import time

from pkgflight.cli import main
from pkgflight.evidence import candidate as workflow
from pkgflight.evidence.manifest import digest
from pkgflight.evidence.verifier import verify_candidate
from pkgflight.types import DecisionStatus


def _args(root, plan, approval, output, wheels):
    return ["candidate", "--repo", str(root), "--plan", str(plan), "--plan-digest", approval,
            "--wheelhouse", str(wheels), "--repository", "https://example.invalid/fixture",
            "--output", str(output), "--format=json"]


def _commit(root, *paths):
    for command in (("add", "--", *paths), ("-c", "user.name=Fixture", "-c", "user.email=fixture@example.invalid",
                                          "commit", "-m", "reviewed fixture change"), ("tag", "-f", "v0.2.0")):
        subprocess.run(["git", "-C", str(root), *command], check=True, capture_output=True, timeout=15)


def _plan(root, tmp_path, capsys):
    plan = tmp_path / "new-plan.json"
    assert main(["plan", "--repo", str(root), "--output", str(plan), "--format=json"]) == 0
    capsys.readouterr()
    return plan, digest(plan.read_bytes())


def test_candidate_persists_verification_and_new_source_uses_new_root(candidate_inputs, tmp_path, artifact_wheelhouse, capsys):
    root, plan, approval = candidate_inputs
    first = tmp_path / "candidate"
    assert main(_args(root, plan, approval, first, artifact_wheelhouse)) == 0
    original = (first / "candidate.json").read_bytes()
    identifier = json.loads(original)["candidate_id"]
    journal = json.loads((first / "run.json").read_bytes())
    assert journal["status"] == "QUALIFIED" and journal["candidate_id"] == identifier
    assert [step["phase"] for step in journal["steps"]] == [
        "source", "build", "archives", "installs", "seal", "verify", "publish_bundle",
    ]
    assert all(step["exit_code"] == 0 for step in journal["steps"])
    assert json.loads((first / "receipts/verification.json").read_bytes())["gate_id"] == "G12"
    capsys.readouterr()
    assert main(["report", "--candidate", str(first), "--format=json"]) == 0
    assert json.loads(capsys.readouterr().out)["state"] == "CANDIDATE_SEALED"
    runtime = root / "src/fixture_demo/__init__.py"
    runtime.write_text(runtime.read_text() + "\n# Reviewed change.\n")
    _commit(root, "src/fixture_demo/__init__.py")
    new_plan, new_approval = _plan(root, tmp_path, capsys)
    second = tmp_path / "next-candidate"
    assert main(_args(root, new_plan, new_approval, second, artifact_wheelhouse)) == 0
    changed = json.loads((second / "candidate.json").read_bytes())
    assert changed["candidate_id"] != identifier
    assert (first / "candidate.json").read_bytes() == original
    assert verify_candidate(first, expected_id=identifier).status is DecisionStatus.QUALIFIED


def test_artifact_change_before_seal_leaves_incomplete_checkpoint(
    candidate_inputs, tmp_path, artifact_wheelhouse, capsys, monkeypatch,
):
    root, plan, approval = candidate_inputs
    target = tmp_path / "candidate"
    install = workflow.verify_installs

    def tamper(*args, **kwargs):
        receipt = install(*args, **kwargs)
        args[1].wheel.path.write_bytes(b"synthetic change after install")
        return receipt

    monkeypatch.setattr(workflow, "verify_installs", tamper)
    assert main(_args(root, plan, approval, target, artifact_wheelhouse)) == 4
    journal = json.loads((target / "run.json").read_bytes())
    assert journal["status"] == "INCOMPLETE" and journal["exit_code"] == 4
    assert journal["steps"][-1] == {"phase": "seal", "exit_code": 4}
    assert not (target / "candidate.json").exists()
    assert json.loads(capsys.readouterr().out)["error"]["code"] == "BUILD_FAILED"


def test_real_build_terminated_before_qualification(candidate_inputs, tmp_path, artifact_wheelhouse, capsys):
    root, _, _ = candidate_inputs
    marker = tmp_path / "backend-started"
    (root / "setup.py").write_text(
        "from pathlib import Path\nfrom time import sleep\n"
        f"Path({str(marker)!r}).touch()\nsleep(40)\n"
    )
    _commit(root, "setup.py")
    plan, approval = _plan(root, tmp_path, capsys)
    output = tmp_path / "candidate"
    source = Path(__file__).resolve().parents[2] / "src"
    with subprocess.Popen(
        [sys.executable, "-m", "pkgflight", *_args(root, plan, approval, output, artifact_wheelhouse)],
        cwd=tmp_path, env=os.environ | {"PYTHONPATH": str(source)}, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
    ) as child:
        try:
            deadline = time.monotonic() + 25
            while not marker.exists() and child.poll() is None and time.monotonic() < deadline:
                time.sleep(0.05)
            assert marker.exists()
            child.send_signal(signal.SIGTERM)
            out, _ = child.communicate(timeout=15)
            assert child.returncode == 4 and json.loads(out)["error"]["code"] == "EXECUTION_FAILED"
        finally:
            if child.poll() is None:
                child.kill()
                child.communicate(timeout=15)
    journal = json.loads((output / "run.json").read_bytes())
    assert journal["signal"] == signal.SIGTERM and journal["status"] == "INCOMPLETE"
    assert journal["steps"][-1] == {"phase": "build", "exit_code": 4}
    assert verify_candidate(output).status is DecisionStatus.INCOMPLETE
