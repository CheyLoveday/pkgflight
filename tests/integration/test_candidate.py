import json
import sys

from pkgflight.cli import main
from pkgflight.evidence.canonical import read_json
from pkgflight.evidence.manifest import candidate_id
from pkgflight.gates.source import digest_bytes

from test_check_report import create_policy


def candidate_inputs(fixture_repo, tmp_path, capsys):
    root = fixture_repo()
    raw = root / "pkgflight.toml"
    cell = f"{sys.version_info.major}.{sys.version_info.minor}"
    raw.write_text(raw.read_text().replace('["3.11", "3.12", "3.13"]', json.dumps([cell])))
    create_policy(root, (("source-check", ["python", "-c", "assert True"], True),))
    plan = tmp_path / "plan.json"
    assert main(["plan", "--repo", str(root), "--output", str(plan), "--format=json"]) == 0
    capsys.readouterr()
    approval = digest_bytes(plan.read_bytes())
    return root, plan, approval


def test_candidate_cli_seals_real_pair_with_receipts(fixture_repo, tmp_path, artifact_wheelhouse, capsys):
    root, plan, approval = candidate_inputs(fixture_repo, tmp_path, capsys)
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
    assert len(set((target / "receipts").iterdir())) == 14
    for item in document["subject"]["artifacts"]:
        data = (target / item["path"]).read_bytes()
        assert digest_bytes(data) == item["sha256"] and len(data) == item["size_bytes"]
