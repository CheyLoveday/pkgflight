from pathlib import Path
import os
import shutil
import subprocess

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
