from copy import deepcopy
import json
import shutil
import socket
import subprocess

from pkgflight.cli import main
from pkgflight.evidence.canonical import canonical_bytes, read_json
from pkgflight.evidence.manifest import candidate_id, digest, receipt_path, seal_witness
from pkgflight.evidence.verifier import verify_candidate
from pkgflight.types import DecisionStatus

def _write_manifest(root, manifest):
    manifest["candidate_id"] = candidate_id(manifest["subject"])
    (root / "candidate.json").write_bytes(canonical_bytes(manifest))
    (root / "receipts/seal.json").write_bytes(canonical_bytes(seal_witness(manifest)))


def test_offline_verifier_accepts_real_candidate_and_refuses_mutations(
    candidate_inputs, tmp_path, artifact_wheelhouse, capsys, monkeypatch,
):
    root, plan, approval = candidate_inputs
    candidate = tmp_path / "candidate"
    args = ["candidate", "--repo", str(root), "--plan", str(plan), "--plan-digest", approval,
            "--wheelhouse", str(artifact_wheelhouse), "--repository", "https://example.invalid/fixture",
            "--output", str(candidate), "--format=json"]
    assert main(args) == 0
    candidate_id_value = json.loads(capsys.readouterr().out)["candidate_id"]
    shutil.rmtree(root)

    def out_of_scope(*args, **kwargs):
        raise AssertionError("offline verifier attempted a subprocess or a socket")

    monkeypatch.setattr(subprocess, "Popen", out_of_scope)
    monkeypatch.setattr(socket, "socket", out_of_scope)
    assert main(["verify", "--candidate", str(candidate), "--expected-id", candidate_id_value, "--format=json"]) == 0
    good = json.loads(capsys.readouterr().out)
    assert good["status"] == "QUALIFIED" and good["witness"]["gate_id"] == "G12"
    assert main(["report", "--candidate", str(candidate), "--format=json"]) == 0
    lifecycle = json.loads(capsys.readouterr().out)
    assert lifecycle["status"] == "QUALIFIED" and lifecycle["publication"] == "NOT_PUBLISHED"

    pristine = read_json((candidate / "candidate.json").read_bytes())
    wheel = next(row["path"] for row in pristine["subject"]["artifacts"] if row["role"] == "wheel")
    sdist = next(row["path"] for row in pristine["subject"]["artifacts"] if row["role"] == "sdist")
    gate_index = 8
    for mode in ("swapped", "bit", "fake_pass", "config", "symlink", "missing", "negative"):
        dest = tmp_path / mode
        shutil.copytree(candidate, dest)
        manifest = deepcopy(pristine)
        gate = manifest["subject"]["gates"][gate_index]
        path = dest / receipt_path(gate["evidence_sha256"][0])
        if mode == "swapped":
            (dest / wheel).write_bytes((dest / sdist).read_bytes())
        elif mode == "bit":
            artifact = dest / wheel
            raw = artifact.read_bytes()
            artifact.write_bytes(bytes([raw[0] ^ 1]) + raw[1:])
        elif mode == "fake_pass":
            gate["summary"] = "Changed claim of successful import"
            _write_manifest(dest, manifest)
        elif mode == "config":
            config = dest / "receipts/config.toml"
            config.write_bytes(config.read_bytes() + b"\n")
        elif mode == "symlink":
            (dest / "extra.link").symlink_to(candidate / "candidate.json")
        elif mode == "missing":
            path.unlink()
        else:
            record = read_json(path.read_bytes())
            record.update(status="fail", reason_code="CHECK_FAILED")
            gate.update(status="fail", reason_code="CHECK_FAILED")
            raw = canonical_bytes(record)
            path.unlink()
            gate["evidence_sha256"] = [digest(raw)]
            (dest / receipt_path(digest(raw))).write_bytes(raw)
            _write_manifest(dest, manifest)
        result = verify_candidate(dest)
        if mode == "missing":
            assert result.status is DecisionStatus.INCOMPLETE and result.reason_code == "missing_evidence"
        elif mode == "negative":
            assert result.status is DecisionStatus.BLOCKED and result.reason_code == "negative_gate"
            (dest / wheel).write_bytes(b"altered distribution")
            damaged = verify_candidate(dest)
            assert damaged.status is DecisionStatus.INVALID and damaged.reason_code == "artifact_digest"
        else:
            assert result.status is DecisionStatus.INVALID, (mode, result)
        if mode in {"swapped", "bit", "fake_pass", "config", "symlink"}:
            assert main(["verify", "--candidate", str(dest), "--format=json"]) == 5
            capsys.readouterr()
    assert main(["report", "--candidate", str(tmp_path / "bit"), "--format=json"]) == 5
    broken = json.loads(capsys.readouterr().out)
    assert broken["verification"]["reason_code"] == "artifact_digest"
