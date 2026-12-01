import hashlib
import json
from pathlib import Path
from random import Random
from string import ascii_letters

import pytest

from pkgflight.types import normalize_repo_path, normalize_version


GOLDEN = Path(__file__).resolve().parents[1] / "golden"


def test_path_and_version_goldens():
    expected = json.loads((GOLDEN / "normalization.json").read_text(encoding="utf-8"))
    for path in expected["accepted_paths"]:
        assert normalize_repo_path(path) == path
    for mutation, path in expected["refused_paths"].items():
        with pytest.raises(ValueError, match="canonical") as refused:
            normalize_repo_path(path)
        assert refused.value is not None, mutation
    for source, normalized in expected["versions"].items():
        assert normalize_version(source) == normalized

    random = Random(expected["seed"])
    for _ in range(20):
        parts = ["".join(random.choices(ascii_letters, k=5)) for _ in range(3)]
        path = "/".join(parts)
        assert normalize_repo_path(path) == path
        with pytest.raises(ValueError):
            normalize_repo_path("/".join([parts[0], "..", *parts[1:]]))


def test_canonical_fixture_against_stdlib_oracle():
    fixture = json.loads((GOLDEN / "canonical.json").read_text(encoding="utf-8"))
    encoded = json.dumps(
        fixture["input"], sort_keys=True, ensure_ascii=False, separators=(",", ":"), allow_nan=False,
    ).encode("utf-8")
    assert encoded == fixture["canonical_utf8"].encode("utf-8")
    assert hashlib.sha256(encoded).hexdigest() == fixture["sha256"]


def test_synthetic_git_fixture_records_source(fixture_repo):
    repo = fixture_repo()
    assert (repo / ".git" / "HEAD").read_text(encoding="utf-8") == "ref: refs/heads/main\n"
    assert (repo / "src" / "fixture_demo" / "__init__.py").is_file()
