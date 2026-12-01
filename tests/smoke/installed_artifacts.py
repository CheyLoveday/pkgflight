"""Install the built wheel and sdist in separate clean environments."""

import argparse
import os
from pathlib import Path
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


def check_install(artifact: Path, wheelhouse: Path, work: Path, version: str, example: Path) -> None:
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
    wheel, = dist.glob("*.whl")
    sdist, = dist.glob("*.tar.gz")
    for artifact in (wheel, sdist):
        with TemporaryDirectory(prefix="pkgflight-install-") as directory:
            check_install(artifact, wheelhouse, Path(directory), version, example)


if __name__ == "__main__":
    main()
