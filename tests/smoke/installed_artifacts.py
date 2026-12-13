"""Install the built wheel and sdist in separate clean environments."""

import argparse
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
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


def check_repository_commands(console: str, work: Path, env: dict, fixture: Path) -> tuple[Path, Path, str]:
    repository = work / "fixture"
    shutil.copytree(fixture, repository)
    env = {key: value for key, value in env.items() if not key.startswith("GIT_")}
    env.update(GIT_CONFIG_NOSYSTEM="1", GIT_CONFIG_GLOBAL=os.devnull)
    def git(*arguments):
        subprocess.run(
            ["git", "-C", str(repository), *arguments], env=env, check=True, capture_output=True, timeout=30,
        )

    for arguments in (
        ("init", "--initial-branch=main", "--object-format=sha1"),
        ("add", "--", "."),
        ("-c", "user.name=Fixture", "-c", "user.email=fixture@example.invalid",
         "commit", "-m", "synthetic source"),
        ("tag", "v0.2.0"),
    ):
        git(*arguments)

    marker = work / "project-imported"
    env["PKGFLIGHT_TEST_MARKER"] = str(marker)

    def invoke(command: str, *arguments: str):
        return subprocess.run(
            [console, command, "--repo", str(repository), "--format=json", *arguments],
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
    valid = config.read_text()
    config.write_text(valid + "\nallow_publish = true\n")
    invalid = invoke("doctor")
    assert invalid.returncode == 3 and json.loads(invalid.stdout)["observations"]["G00"]["status"] == "failure"
    assert not marker.exists()
    (repository / "escape").unlink()
    commands = (
        '[[checks.commands]]\nid = "unit-tests"\n'
        'argv = ["python", "-c", "from pathlib import Path; assert Path(\'pyproject.toml\').exists()"]\n'
        'timeout_seconds = 10\nrequired = true'
    )
    cell = f"{sys.version_info.major}.{sys.version_info.minor}"
    config.write_text(valid.replace("inspection-only", "pure-python").replace("commands = []", commands)
                      .replace("pkgflight-config/v1", "pkgflight-config/v1.1")
                      .replace('["3.11", "3.12", "3.13"]', json.dumps([cell])))
    git("add", "--", "pkgflight.toml")
    git("-c", "user.name=Fixture", "-c", "user.email=fixture@example.invalid", "commit", "-m", "approved policy")
    git("tag", "-f", "v0.2.0")
    plan = work / "plan.json"
    output = work / "check"
    planned = invoke("plan", "--output", str(plan))
    assert planned.returncode == 0, planned
    approval = json.loads(planned.stdout)["plan_sha256"]
    refused = invoke("check", "--plan", str(plan), "--output", str(output))
    assert refused.returncode == 6 and not output.exists()
    checked = invoke("check", "--plan", str(plan), "--plan-digest", approval, "--output", str(output))
    assert checked.returncode == 0, checked
    document = json.loads(checked.stdout)
    assert document["decision"]["status"] == "QUALIFIED" and document["scope"] == "source"
    assert json.loads((output / "check.json").read_text()) == document
    return repository, plan, approval


def check_installed_verifier(artifact, wheelhouse, work, env, console, python, repository, plan, approval):
    pip = ["-I", "-m", "pip", "install", "--no-index", "--find-links", str(wheelhouse)]
    subprocess.run([python, *pip, "build==1.3.0"], cwd=work, env=env, check=True, timeout=60)
    candidate = work / "candidate"
    built = subprocess.run(
        [console, "candidate", "--repo", str(repository), "--plan", str(plan), "--plan-digest", approval,
         "--repository", "https://example.invalid/synthetic-fixture", "--wheelhouse", str(wheelhouse),
         "--output", str(candidate), "--format=json"],
        cwd=work, env=env, capture_output=True, text=True, timeout=120,
    )
    assert built.returncode == 0, built
    identifier = json.loads(built.stdout)["candidate_id"]
    shutil.rmtree(repository)
    clean = work / "independent-verifier"
    clean.mkdir()
    environment = clean / "venv"
    venv.EnvBuilder(with_pip=True).create(environment)
    bin_directory = environment / "bin"
    subprocess.run([str(bin_directory / "python"), *pip, str(artifact)], cwd=clean, env=env, check=True, timeout=60)
    offline = {"PATH": str(bin_directory), "LANG": "C.UTF-8"}
    verify = [str(bin_directory / "pkgflight"), "verify", "--candidate", str(candidate),
              "--expected-id", identifier, "--format=json"]
    checked = subprocess.run(verify, cwd=clean, env=offline, capture_output=True, text=True, timeout=30)
    assert checked.returncode == 0 and json.loads(checked.stdout)["witness"]["gate_id"] == "G12", checked
    wheel, = (candidate / "artifacts").glob("*.whl")
    data = wheel.read_bytes()
    wheel.write_bytes(bytes([data[0] ^ 1]) + data[1:])
    refused = subprocess.run(verify, cwd=clean, env=offline, capture_output=True, text=True, timeout=30)
    assert refused.returncode == 5 and json.loads(refused.stdout)["reason_code"] == "artifact_digest", refused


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
    repository, plan, approval = check_repository_commands(console, work, env, fixture)
    if artifact.suffix == ".whl":
        check_installed_verifier(artifact, wheelhouse, work, env, console, python, repository, plan, approval)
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
            check_install(artifact, wheelhouse, Path(directory).resolve(strict=True), version, example, fixture)


if __name__ == "__main__":
    main()
