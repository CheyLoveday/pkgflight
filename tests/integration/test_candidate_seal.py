import json
import sys

from pkgflight.cli import main
from pkgflight.evidence.canonical import read_json
from pkgflight.evidence.manifest import candidate_id
from pkgflight.gates.source import digest_bytes

def test_candidate_cli_seals_and_verifies_real_pair(candidate_inputs, tmp_path, artifact_wheelhouse, capsys):
    root, plan, approval = candidate_inputs
    target = tmp_path / "candidate"
    args = ["candidate", "--repo", str(root), "--plan", str(plan), "--wheelhouse", str(artifact_wheelhouse),
            "--python", sys.executable, "--repository", "https://example.invalid/pkgflight-fixture",
            "--output", str(target), "--format=json"]
    assert main(args) == 6 and not target.exists()
    capsys.readouterr()
    assert main(args + ["--plan-digest", approval]) == 0
    document = json.loads(capsys.readouterr().out)
    manifest = read_json((target / "candidate.json").read_bytes(), require_canonical=True)
    assert manifest == document and candidate_id(document["subject"]) == document["candidate_id"]
    assert len(set((target / "receipts").iterdir())) == 15
    assert read_json((target / "receipts/verification.json").read_bytes())["gate_id"] == "G12"
    for item in document["subject"]["artifacts"]:
        data = (target / item["path"]).read_bytes()
        assert digest_bytes(data) == item["sha256"] and len(data) == item["size_bytes"]
