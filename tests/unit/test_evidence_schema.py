from copy import deepcopy
from pathlib import Path
import tomllib

import pytest

from pkgflight.evidence.canonical import EvidenceError, canonical_bytes, read_json
from pkgflight.evidence.schema import CANDIDATE, CONFIG, GATE, PUBLICATION, read_document, validate_document


ROOT = Path(__file__).resolve().parents[2]
BUNDLE = ROOT / "docs/design/PkgFlight_Dev_Bundle_20261104"


def runtime_candidate():
    candidate = read_json((BUNDLE / "examples/candidate.example.json").read_bytes())
    candidate["subject"]["gates"] = candidate["subject"]["gates"][:11]
    return candidate


def test_canonical_golden_and_transport():
    fixture = (ROOT / "tests/golden/canonical-evidence-v1.json").read_bytes()
    item = {"Ω": [2, 1, False, None], "é": "café", "a": {"z": 0, "A": "雪"}}
    assert canonical_bytes(item) == fixture
    assert read_json(fixture, require_canonical=True) == item
    pretty = b'{"b": 2, "a":1}\n'
    assert canonical_bytes(read_json(pretty)) == b'{"a":1,"b":2}'
    with pytest.raises(EvidenceError, match="noncanonical_encoding"):
        read_json(pretty, require_canonical=True)


@pytest.mark.parametrize("payload,reason", [
    (b'{"nested":{"a":1,"a":2}}', "duplicate_key"),
    (br'{"e\u0301":1}', "non_nfc_string"),
    (br'{"a":"\ud800"}', "invalid_unicode_scalar"),
    (b'{"a":3.0}', "unsupported_json_number"),
    (b'{"a":NaN}', "unsupported_json_number"),
    (b'{"a":Infinity}', "unsupported_json_number"),
    (b'\xef\xbb\xbf{}', "utf8_bom"),
    (b'[]', "expected_object"),
    (b'{"a":' + b'[' * 70 + b'0' + b']' * 70 + b'}', "json_depth"),
])
def test_reader_denies_ambiguous_inputs(payload, reason):
    with pytest.raises(EvidenceError, match=reason):
        read_json(payload)


def test_all_four_offline_versioned_schemas():
    config = tomllib.loads((BUNDLE / "examples/pkgflight.toml").read_text())
    publication = (BUNDLE / "examples/publication.example.json").read_bytes()
    candidate = runtime_candidate()
    validate_document(config, CONFIG)
    read_document(publication, PUBLICATION)
    validate_document(candidate["subject"]["gates"][0], GATE)
    read_document(canonical_bytes(candidate), CANDIDATE, require_canonical=True)
    assert len(candidate["subject"]["gates"]) == 11
    with pytest.raises(EvidenceError, match="schema_violation"):
        read_document((BUNDLE / "examples/candidate.example.json").read_bytes(), CANDIDATE)
    with pytest.raises(EvidenceError, match="unsupported_schema_version"):
        validate_document(candidate | {"schema_version": "pkgflight-candidate/v2"}, CANDIDATE)


@pytest.mark.parametrize("change", ["gate_order", "unsafe_path", "duplicate_role", "unclosed_nested"])
def test_candidate_cross_field_and_nested_checks(change):
    manifest = deepcopy(runtime_candidate())
    subject = manifest["subject"]
    if change == "gate_order":
        subject["gates"][0], subject["gates"][1] = subject["gates"][1], subject["gates"][0]
    elif change == "unsafe_path":
        subject["artifacts"][0]["filename"] = "bundle/escape.tar.gz"
        subject["artifacts"][0]["path"] = "artifacts/bundle/escape.tar.gz"
    elif change == "duplicate_role":
        subject["artifacts"][1]["role"] = "sdist"
    else:
        subject["gates"][3]["extra"] = {"pretend": True}
    with pytest.raises(EvidenceError):
        validate_document(manifest, CANDIDATE)
