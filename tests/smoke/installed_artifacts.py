"""Install the built wheel and sdist in separate clean environments."""

import argparse
import json
import os
from pathlib import Path
import shutil
import subprocess
from tempfile import TemporaryDirectory
import tomllib
import venv


METADATA_CHECK = """
import importlib.metadata
import importlib.util
from pathlib import Path
import sys

import pkgflight

package = importlib.metadata.distribution("pkgflight")
assert package.metadata["Name"] == "pkgflight"
assert pkgflight.__version__ == package.version == sys.argv[1]
assert Path(pkgflight.__file__).is_relative_to(Path(sys.prefix))
assert importlib.util.find_spec("copier") is None
assert importlib.util.find_spec("pytest") is None
assert importlib.util.find_spec("build") is None
assert importlib.util.find_spec("packaging") is not None
assert not {"copier", "packaging", "build", "twine", "jsonschema"} & sys.modules.keys()
"""

POLICY_CHECK = """
from pathlib import Path
import sys

from pkgflight.config import load_policy
from pkgflight.types import ErrorCode, PkgFlightError

example = Path(sys.argv[1]).read_bytes()
assert load_policy(example).to_dict()["project"]["distribution"] == "examplepkg"
try:
    load_policy(example + b"\\nallow_publish = true\\n")
except PkgFlightError as exc:
    assert exc.code is ErrorCode.CONFIG_INVALID
else:
    raise AssertionError("installed validator accepted automatic publication")
"""


def check_static_commands(console: str, work: Path, env: dict, fixture: Path) -> None:
    repository = work / "fixture"
    shutil.copytree(fixture, repository)
    env = {key: value for key, value in env.items() if not key.startswith("GIT_")}
    env.update(GIT_CONFIG_NOSYSTEM="1", GIT_CONFIG_GLOBAL=os.devnull)
    for arguments in (
        ("init", "--initial-branch=main", "--object-format=sha1"),
        ("add", "--", "."),
        ("-c", "user.name=Fixture", "-c", "user.email=fixture@example.invalid",
         "commit", "-m", "synthetic source"),
        ("tag", "v0.2.0"),
    ):
        subprocess.run(
            ["git", "-C", str(repository), *arguments], env=env, check=True, capture_output=True, timeout=30,
        )

    marker = work / "project-imported"
    env["PKGFLIGHT_TEST_MARKER"] = str(marker)

    def invoke(command: str):
        return subprocess.run(
            [console, command, "--repo", str(repository), "--format=json"],
            cwd=work, env=env, capture_output=True, text=True, timeout=30,
        )

    inspect = invoke("inspect")
    doctor = invoke("doctor")
    assert inspect.returncode == doctor.returncode == 0, (inspect, doctor)
    assert invoke("doctor").stdout == doctor.stdout
    document = json.loads(doctor.stdout)
    assert document["status"] == "READY" and document["qualification"] == "NOT_RUN"
    assert document["config"]["profile"] == "inspection-only"
    assert json.loads(inspect.stdout)["observations"]["G00"]["status"] == "unknown"
    (repository / "escape").symlink_to(work / "outside.txt")
    blocked = invoke("doctor")
    assert blocked.returncode == 2 and json.loads(blocked.stdout)["observations"]["G03"]["status"] == "failure"
    config = repository / "pkgflight.toml"
    config.write_text(config.read_text() + "\nallow_publish = true\n")
    invalid = invoke("doctor")
    assert invalid.returncode == 3 and json.loads(invalid.stdout)["observations"]["G00"]["status"] == "failure"
    assert not marker.exists()


def check_install(
    artifact: Path, wheelhouse: Path, work: Path, version: str, example: Path, fixture: Path,
) -> None:
    environment = work / "venv"
    venv.EnvBuilder(with_pip=True).create(environment)
    bin_directory = environment / ("Scripts" if os.name == "nt" else "bin")
    suffix = ".exe" if os.name == "nt" else ""
    python = str(bin_directory / f"python{suffix}")
    console = str(bin_directory / f"pkgflight{suffix}")
    env = os.environ.copy()
    env.pop("PYTHONPATH", None)
    env.pop("PYTHONHOME", None)
    env["PIP_CONFIG_FILE"] = os.devnull
    subprocess.run(
        [python, "-I", "-m", "pip", "install", "--no-index", "--find-links", str(wheelhouse),
         str(artifact)],
        cwd=work, env=env, check=True, timeout=120,
    )
    subprocess.run([python, "-I", "-c", METADATA_CHECK, version], cwd=work, env=env,
                   check=True, timeout=30)
    subprocess.run([python, "-I", "-c", POLICY_CHECK, str(example)], cwd=work, env=env,
                   check=True, timeout=30)

    for command in ([console, "--version"], [python, "-I", "-m", "pkgflight", "--version"]):
        result = subprocess.run(command, cwd=work, env=env, check=True, capture_output=True,
                                text=True, timeout=30)
        assert result.stdout.strip() == f"pkgflight {version}", result.stdout
        assert not result.stderr, result.stderr

    destination = work / "generated"
    result = subprocess.run(
        [console, "init", "--template", "unused", "--destination", str(destination)],
        cwd=work, env=env, capture_output=True, text=True, timeout=30,
    )
    assert result.returncode == 4 and "DEPENDENCY_MISSING" in result.stderr, result
    assert not result.stdout and not destination.exists(), result
    check_static_commands(console, work, env, fixture)
    print(f"Installed and exercised {artifact.name}")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("dist", type=Path)
    parser.add_argument("wheelhouse", type=Path)
    args = parser.parse_args()
    dist = args.dist.resolve()
    wheelhouse = args.wheelhouse.resolve()
    root = Path(__file__).resolve().parents[2]
    version = tomllib.loads((root / "pyproject.toml").read_text())["project"]["version"]
    example = root / "docs/design/PkgFlight_Dev_Bundle_20261104/examples/pkgflight.toml"
    fixture = root / "tests/fixtures/good-pure"
    wheel, = dist.glob("*.whl")
    sdist, = dist.glob("*.tar.gz")
    for artifact in (wheel, sdist):
        with TemporaryDirectory(prefix="pkgflight-install-") as directory:
            check_install(artifact, wheelhouse, Path(directory), version, example, fixture)


if __name__ == "__main__":
    main()
