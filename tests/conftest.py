import hashlib
import json
from pathlib import Path
import os
import shutil
import subprocess
import sys

import pytest


FIXTURES = Path(__file__).parent / "fixtures"


@pytest.fixture
def artifact_wheelhouse():
    value = os.environ.get("PKGFLIGHT_TEST_WHEELHOUSE")
    if value is None:
        pytest.skip("Set PKGFLIGHT_TEST_WHEELHOUSE to the hash-pinned CI wheelhouse.")
    return Path(value).resolve(strict=True)


@pytest.fixture
def fixture_repo(tmp_path, monkeypatch):
    """Make a small temporary repository from synthetic package sources."""
    monkeypatch.setenv("GIT_CONFIG_NOSYSTEM", "1")
    monkeypatch.setenv("GIT_CONFIG_GLOBAL", "/dev/null")
    monkeypatch.setenv("GIT_CONFIG_COUNT", "0")

    def make(name="good-pure"):
        destination = tmp_path / name
        shutil.copytree(FIXTURES / name, destination)
        for args in (
            ("init", "--initial-branch=main", "--object-format=sha1"),
            ("add", "--", "."),
            ("-c", "user.name=Fixture", "-c", "user.email=fixture@example.invalid",
             "commit", "-m", "fixture"),
        ):
            subprocess.run(["git", "-C", str(destination), *args], check=True, capture_output=True,
                           timeout=15)
        return destination

    return make


@pytest.fixture
def candidate_inputs(fixture_repo, tmp_path, capsys):
    from pkgflight.cli import main

    root = fixture_repo()
    config = root / "pkgflight.toml"
    cell = f"{sys.version_info.major}.{sys.version_info.minor}"
    command = (
        '[[checks.commands]]\nid = "source-check"\nargv = ["python", "-c", "assert True"]\n'
        'timeout_seconds = 10\nrequired = true'
    )
    config.write_text(config.read_text().replace("inspection-only", "pure-python")
                      .replace("pkgflight-config/v1", "pkgflight-config/v1.1")
                      .replace('["3.11", "3.12", "3.13"]', json.dumps([cell]))
                      .replace("commands = []", command))
    for args in (("add", "pkgflight.toml"),
                 ("-c", "user.name=Fixture", "-c", "user.email=fixture@example.invalid",
                  "commit", "-m", "approved candidate fixture"),
                 ("tag", "v0.2.0")):
        subprocess.run(["git", "-C", str(root), *args], check=True, capture_output=True, timeout=15)
    plan = tmp_path / "plan.json"
    assert main(["plan", "--repo", str(root), "--output", str(plan), "--format=json"]) == 0
    capsys.readouterr()
    return root, plan, "sha256:" + hashlib.sha256(plan.read_bytes()).hexdigest()
