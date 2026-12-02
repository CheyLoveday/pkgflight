from copy import deepcopy
from hashlib import sha256
import json
from pathlib import Path

import pytest

from pkgflight.config import load_policy, resolved_policy_bytes
from pkgflight.evidence.canonical import EvidenceError, read_json
from pkgflight.evidence.manifest import PRESEAL_GATES, candidate_id, digest, prepare_bundle, receipt_path, write_candidate
from pkgflight.gates.evaluate import GateFact, GateReason
from pkgflight.types import GateStatus


BUNDLE = Path(__file__).resolve().parents[2] / "docs/design/PkgFlight_Dev_Bundle_20261104"


def inputs(config=None):
    data = json.loads((BUNDLE / "examples/candidate.example.json").read_bytes())["subject"]
    data.pop("gates")
    data.pop("artifacts")
    config = config if config is not None else (BUNDLE / "examples/pkgflight.toml").read_bytes()
    policy = resolved_policy_bytes(load_policy(config))
    data["policy"].update(config_sha256=digest(config), resolved_sha256=digest(policy))
    artifacts = {"sdist": ("examplepkg-0.2.0.tar.gz", b"synthetic sdist"),
                 "wheel": ("examplepkg-0.2.0-py3-none-any.whl", b"synthetic wheel")}
    evidence = {gate: (GateFact(GateStatus.PASS, GateReason.OK, "Synthetic test data.", (digest(b"oracle"),)),
                       {"test_data": gate.value}) for gate in PRESEAL_GATES}
    return data, config, policy, artifacts, evidence


def oracle(subject):
    body = json.dumps(subject, ensure_ascii=False, separators=(",", ":"), sort_keys=True).encode("utf-8")
    return "sha256:" + sha256(b"pkgflight:candidate:v1\n" + body).hexdigest()


def test_archived_example_hash_and_runtime_manifest_oracle(tmp_path):
    archived = json.loads((BUNDLE / "examples/candidate.example.json").read_bytes())
    assert oracle(archived["subject"]) == candidate_id(archived["subject"]) == archived["candidate_id"]
    candidate, files = prepare_bundle(*inputs())
    doc = candidate.to_dict()
    assert oracle(doc["subject"]) == candidate.candidate_id
    assert prepare_bundle(*inputs())[0].candidate_id == candidate.candidate_id
    assert len(doc["subject"]["gates"]) == 11
    assert files["receipts/seal.json"] != b""
    source = tmp_path / "source"
    source.mkdir()
    destination = tmp_path / "candidate"
    with pytest.raises(EvidenceError, match="unexpected_bundle_files"):
        write_candidate(destination, source, candidate, files | {"artifacts/extra.whl": b"unexpected"})
    assert not destination.exists()
    write_candidate(destination, source, candidate, files)
    assert read_json((destination / "candidate.json").read_bytes(), require_canonical=True) == doc
    with pytest.raises(FileExistsError):
        write_candidate(destination, source, candidate, files)
    assert (destination / "artifacts/examplepkg-0.2.0.tar.gz").read_bytes() == b"synthetic sdist"


def test_raw_artifact_and_config_byte_identity_changes():
    subject, config, policy, artifacts, observations = inputs()
    one, _ = prepare_bundle(subject, config, policy, artifacts, observations)
    changed = artifacts | {"wheel": (artifacts["wheel"][0], artifacts["wheel"][1] + b"!")}
    two, _ = prepare_bundle(subject, config, policy, changed, observations)
    assert one.candidate_id != two.candidate_id
    with pytest.raises(EvidenceError, match="policy_digest_mismatch"):
        prepare_bundle(subject, config + b"\n", policy, artifacts, observations)
    assert prepare_bundle(*inputs(config + b"\n"))[0].candidate_id != one.candidate_id


def test_writer_refuses_payload_changed_after_manifest_preparation(tmp_path):
    candidate, files = prepare_bundle(*inputs())
    source = tmp_path / "source"
    source.mkdir()
    output = tmp_path / "candidate"
    gate = candidate.to_dict()["subject"]["gates"][0]
    for path in ("artifacts/examplepkg-0.2.0-py3-none-any.whl", "receipts/config.toml",
                 "receipts/seal.json", receipt_path(gate["evidence_sha256"][0])):
        with pytest.raises(EvidenceError, match="bundle_content_mismatch"):
            write_candidate(output, source, candidate, files | {path: files[path] + b"!"})
        assert not output.exists()


def test_missing_gate_wrong_role_and_mismatching_config_refuse():
    subject, config, policy, artifacts, observations = inputs()
    with pytest.raises(EvidenceError, match="missing_or_extra_gate"):
        prepare_bundle(subject, config, policy, artifacts, {key: observations[key] for key in PRESEAL_GATES[1:]})
    with pytest.raises(EvidenceError, match="artifact_identity"):
        prepare_bundle(subject, config, policy, {"sdist": artifacts["wheel"], "wheel": artifacts["sdist"]}, observations)
    wrong = deepcopy(subject)
    wrong["source"]["tag"] = "v0.3"
    with pytest.raises(EvidenceError, match="policy_or_tag_identity"):
        prepare_bundle(wrong, config, policy, artifacts, observations)
