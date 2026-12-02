from dataclasses import replace
from datetime import datetime, timedelta, timezone
import io
import shutil
import zipfile

from pkgflight.adapters.indexes import RetryPolicy, readback_candidate
from pkgflight.evidence.canonical import canonical_bytes
from pkgflight.evidence.handoff import ArtifactLocator
from pkgflight.evidence.manifest import digest
from pkgflight.reports import release_handoff

from test_stage_readback import sealed_bundle, warehouse_mock


def store_archive(candidate, omit=None):
    output = io.BytesIO()
    with zipfile.ZipFile(output, "w", compression=zipfile.ZIP_DEFLATED) as archive:
        for path in sorted(candidate.rglob("*")):
            relative = path.relative_to(candidate).as_posix()
            if path.is_file() and relative != omit:
                archive.writestr(relative, path.read_bytes())
    return output.getvalue()


def test_reviewer_can_recreate_handoff_and_hold_missing_evidence(
    candidate_inputs, tmp_path, artifact_wheelhouse, capsys,
):
    root, candidate, payloads = sealed_bundle(candidate_inputs, tmp_path, artifact_wheelhouse, capsys)
    shutil.rmtree(candidate_inputs[0])
    checked_at = datetime(2026, 12, 2, 12, tzinfo=timezone.utc)
    review = checked_at + timedelta(days=1)
    with warehouse_mock(candidate, payloads) as (transport, *_):
        observed = readback_candidate(root, candidate.candidate_id, transport,
                                      retry=RetryPolicy(backoff_seconds=0), observed_at=checked_at)
    archive = store_archive(root)
    locator = ArtifactLocator("example/pure-fixture", 123, 456, digest(archive), review + timedelta(days=1))
    reads = []

    def fetch(ref, maximum):
        reads.append(ref.artifact_id)
        assert len(archive) < maximum
        return archive

    def build(stage=observed, custody=locator, transport=fetch):
        return release_handoff(root, candidate.candidate_id, stage=stage, locator=custody,
                               fetch_archive=transport, checked_at=checked_at, review_until=review)

    packet = build()
    assert packet["state"] == "MOCK_REVIEW_READY"
    assert packet["manifest_sha256"] == candidate.manifest_sha256
    assert packet["source"]["commit"] and packet["source"]["source_tree_sha256"]
    assert packet["policy"]["config_sha256"] and packet["policy"]["resolved_sha256"]
    assert [row["gate_id"] for row in packet["gates"]] == [f"G{i:02d}" for i in range(14)]
    assert [row["sha256"] for row in packet["artifacts"]] == [row.downloaded_sha256 for row in observed.files]
    assert packet["human_decision"] == {"decision": None, "reviewer": None, "approval_reference": None}
    assert packet["custody"]["artifact_id"] == 456 and packet["custody"]["archive_sha256"] == digest(archive)
    assert canonical_bytes(packet) == canonical_bytes(build()) and reads == [456, 456]

    altered = replace(observed, files=(observed.files[0], replace(observed.files[1], downloaded_sha256="")))
    holds = (
        (build(stage=altered), "exact_stage_readback"),
        (build(custody=replace(locator, expires_at=checked_at)), "artifact_retention"),
        (build(transport=None), "reproducible_custody_fetch"),
    )
    for result, reason in holds:
        assert result["state"] == "INCOMPLETE" and reason in result["missing_evidence"]
        assert result["human_decision"]["decision"] is None
    assert reads == [456, 456]
    bad_fetch = build(transport=lambda ref, limit: archive + b"different")
    assert "immutable_artifact_fetch_verification" in bad_fetch["missing_evidence"]
    incomplete = store_archive(root, omit="candidate.json")
    incomplete_locator = replace(locator, archive_sha256=digest(incomplete))
    withheld = build(custody=incomplete_locator, transport=lambda ref, limit: incomplete)
    assert withheld["state"] == "INCOMPLETE"
    assert "immutable_artifact_fetch_verification" in withheld["missing_evidence"]
