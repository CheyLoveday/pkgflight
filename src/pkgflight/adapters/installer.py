"""Exercise the exact reviewed artifacts in separate disposable environments."""

from collections.abc import Iterable
from dataclasses import asdict, dataclass
from importlib import metadata
import json
import os
from pathlib import Path
import platform
import re
import stat
import subprocess
import sys
from tempfile import TemporaryDirectory
from time import monotonic

from packaging.specifiers import SpecifierSet
from packaging.utils import canonicalize_name
from packaging.version import Version

from ..config import load_repository_policy
from ..gates.artifacts import DistributionMetadata, _requirements, reconcile_metadata
from ..gates.evaluate import GateFact, GateReason
from ..gates.source import SOURCE_PYTHON_MATRIX, digest_bytes, source_json_bytes
from ..types import GateId, GateStatus, require_digest
from .builder import ArtifactFile, BuildReceipt, offline_environment, snapshot_wheelhouse
from .runner import OutputLimit, run_process


_OUTPUT_LIMIT = 1024 * 1024
_EXTRA_LIMIT = 16
_SCRIPT_NAME = re.compile(r"[A-Za-z0-9][A-Za-z0-9_.-]{0,127}")
_IMPORT_PROBE = """
import importlib
from importlib.metadata import distribution
import json
from pathlib import Path
import sys
import sysconfig

expected_prefix = Path(sys.argv[1]).resolve(strict=True)
prefix = Path(sys.prefix).resolve(strict=True)
if prefix != expected_prefix or sys.prefix == sys.base_prefix:
    raise RuntimeError("unexpected Python environment")
site = Path(sysconfig.get_path("purelib")).resolve(strict=True)
if not site.is_relative_to(prefix):
    raise RuntimeError("unexpected site-packages")
dist = distribution(sys.argv[2])
if Path(dist.locate_file("")).resolve(strict=True) != site or dist.files is None:
    raise RuntimeError("distribution is outside target site-packages")
claimed = {Path(dist.locate_file(item)).resolve() for item in dist.files}
imports = []
for target in sys.argv[3:]:
    package = importlib.import_module(target)
    path = Path(package.__file__).resolve(strict=True)
    if not path.is_relative_to(site) or path not in claimed:
        raise RuntimeError("import did not come from an installed distribution member")
    imports.append([target, path.relative_to(site).as_posix()])
print(json.dumps({
    "name": dist.metadata["Name"], "version": dist.version,
    "requires_python": dist.metadata["Requires-Python"],
    "requirements": dist.requires or [], "imports": imports,
}))
"""


class InstallError(ValueError):
    pass


@dataclass(frozen=True, slots=True)
class InstallStep:
    step: str
    exit_code: int | None
    result: str
    stdout_sha256: str | None = None
    stderr_sha256: str | None = None


@dataclass(frozen=True, slots=True)
class InstalledMetadata:
    name: str
    version: str
    requires_python: str
    imports: tuple[tuple[str, str], ...]


@dataclass(frozen=True, slots=True)
class InstallReceipt:
    kind: str
    artifact_sha256: str
    extra: str | None
    installed: InstalledMetadata | None
    steps: tuple[InstallStep, ...]
    result: str

    @property
    def passed(self) -> bool:
        return self.result == "passed"


@dataclass(frozen=True, slots=True)
class InstallQualification:
    subject_sha256: str
    python: str
    platform: str
    pip_version: str
    declared_extras: tuple[str, ...]
    observations: tuple[InstallReceipt, ...]
    scripts: tuple[str, ...]

    def completed(self, observation: InstallReceipt) -> bool:
        expected = ("venv", "install", "pip_check", "import", *(f"cli:{name}" for name in self.scripts))
        if (not observation.passed or observation.installed is None or not observation.installed.imports
                or tuple(step.step for step in observation.steps) != expected):
            return False
        try:
            return all(step.result == "passed" and type(step.exit_code) is int and step.exit_code == 0
                       and require_digest(step.stdout_sha256) and require_digest(step.stderr_sha256)
                       for step in observation.steps)
        except ValueError:
            return False

    def facts(self) -> dict[GateId, GateFact]:
        results = {}
        evidence = (digest_bytes(source_json_bytes(asdict(self))),)
        for kind, gate in (("wheel", GateId.G08), ("sdist", GateId.G09)):
            base = [item for item in self.observations if item.kind == kind and item.extra is None]
            passed = len(base) == 1 and self.completed(base[0])
            results[gate] = GateFact(
                GateStatus.PASS if passed else GateStatus.FAIL,
                GateReason.OK if passed else GateReason.INSTALLED_ARTIFACT_FAILED,
                f"{kind} install, import, CLI and dependency checks passed." if passed else
                f"{kind} lacks complete passing install, import, CLI and dependency evidence.",
                evidence,
            )
        return results


def _run_step(step, argv, cwd, environment, deadline):
    if monotonic() >= deadline:
        return InstallStep(step, None, "timeout"), b""
    try:
        streams, code = run_process(tuple(argv), cwd, environment, deadline=deadline, max_output_bytes=_OUTPUT_LIMIT)
    except (TimeoutError, subprocess.TimeoutExpired):
        return InstallStep(step, None, "timeout"), b""
    except OutputLimit:
        return InstallStep(step, None, "output_limit"), b""
    except OSError:
        return InstallStep(step, None, "execution_error"), b""
    result = "passed" if code == 0 else "failed"
    return InstallStep(step, code, result, digest_bytes(streams["stdout"]), digest_bytes(streams["stderr"])), (
        bytes(streams["stdout"])
    )


def _installed(stdout: bytes, expected: DistributionMetadata, targets: tuple[str, ...]) -> InstalledMetadata:
    document = json.loads(stdout.splitlines()[-1])
    name, version = document["name"], document["version"]
    requires = str(SpecifierSet(document["requires_python"]))
    imports = tuple(tuple(item) for item in document["imports"])
    if (canonicalize_name(name, validate=True) != expected.name or str(Version(version)) != expected.version
            or requires != expected.requires_python or _requirements(document["requirements"]) != expected.requirements
            or tuple(name for name, _ in imports) != targets):
        raise ValueError("installed identity or imports disagree with the archive")
    return InstalledMetadata(name, version, requires, imports)


def _install_one(kind, artifact, local, expected, targets, scripts, extra, cwd, environment, deadline, interpreter):
    steps = []
    installed = None

    def run(step, argv, env=environment):
        evidence, stdout = _run_step(step, argv, cwd, env, deadline)
        steps.append(evidence)
        if evidence.result != "passed":
            raise InstallError(step + "_" + evidence.result)
        return stdout

    def receipt(result):
        return InstallReceipt(kind, artifact.sha256, extra, installed, tuple(steps), result)

    try:
        venv = cwd / "venv"
        run("venv", (str(interpreter), "-I", "-m", "venv", "--without-pip", str(venv)))
        python = venv / "bin" / "python"
        pip = (sys.executable, "-I", "-m", "pip", "--python", str(python))
        target = str(local) if extra is None else f"{expected.name}[{extra}] @ {local.as_uri()}"
        run("install", (*pip, "install", "--no-input", "--no-compile", target))
        run("pip_check", (*pip, "check"))
        env = environment | {"PATH": os.pathsep.join((str(python.parent), os.defpath))}
        data = run("import", (str(python), "-I", "-c", _IMPORT_PROBE, str(venv), expected.name, *targets), env)
        try:
            installed = _installed(data, expected, targets)
        except (ValueError, KeyError, IndexError, TypeError) as error:
            raise InstallError("installed_metadata_invalid") from error
        for name in scripts:
            if not _SCRIPT_NAME.fullmatch(name):
                raise InstallError("invalid_script_name")
            script = python.parent / name
            try:
                info = script.lstat()
                if not stat.S_ISREG(info.st_mode) or info.st_nlink != 1:
                    raise OSError
            except OSError as error:
                raise InstallError("script_unavailable") from error
            run(f"cli:{name}", (str(script), "--help"), env)
    except InstallError as error:
        return receipt(str(error))
    return receipt("passed")


def verify_installs(
    root: Path, build: BuildReceipt, wheelhouse: Path, *, approved: bool, timeout_seconds: int = 240,
    python_executable: Path | None = None,
) -> InstallQualification:
    if approved is not True:
        raise InstallError("install_not_approved")
    if type(timeout_seconds) is not int or not 1 <= timeout_seconds <= 3600:
        raise InstallError("invalid_install_timeout")
    root = root.resolve(strict=True)
    qualified = reconcile_metadata(root, build)
    if not qualified.passed:
        raise InstallError("artifact_metadata_not_qualified")
    assert qualified.wheel is not None and qualified.sdist is not None
    settings = load_repository_policy(root).policy.settings
    targets = tuple(settings["project"]["import_targets"])
    interpreter = Path(os.path.abspath(python_executable or sys.executable))
    if interpreter.resolve().is_relative_to(root):
        raise InstallError("install_python_inside_source")
    scripts = tuple(name for group, name, _ in qualified.entry_points if group in ("console_scripts", "gui_scripts"))
    extras = qualified.wheel.extras
    raw: tuple[tuple[str, ArtifactFile, DistributionMetadata], ...] = (
        ("wheel", build.wheel, qualified.wheel), ("sdist", build.sdist, qualified.sdist),
    )
    receipts = []
    with TemporaryDirectory(prefix="pkgflight-install-") as area:
        scratch = Path(area).resolve(strict=True)
        wheels = scratch / "wheels"
        _, wheel_inputs = snapshot_wheelhouse(wheelhouse, wheels)
        if wheel_inputs != build.wheelhouse:
            raise InstallError("install_wheelhouse_does_not_match_build")
        inputs = scratch / "inputs"
        inputs.mkdir()
        deadline = monotonic() + timeout_seconds
        python_version, host = platform.python_version(), platform.platform()
        implementation = platform.python_implementation()
        if python_executable is not None:
            probe = scratch / "probe"
            probe.mkdir()
            command = (str(interpreter), "-I", "-c",
                       "import json, platform; print(json.dumps([platform.python_version(), "
                       "platform.platform(), platform.python_implementation()]))")
            evidence, stdout = _run_step("interpreter", command, probe, offline_environment(wheels, probe), deadline)
            try:
                if evidence.result != "passed":
                    raise ValueError
                python_version, host, implementation = json.loads(stdout)
                if not all(isinstance(value, str) and value for value in (python_version, host, implementation)):
                    raise ValueError
            except (TypeError, ValueError) as error:
                raise InstallError("install_python_unavailable") from error
        if (implementation != "CPython" or python_version not in SOURCE_PYTHON_MATRIX
                or python_version.rsplit(".", 1)[0] not in settings["project"]["supported_python"]):
            raise InstallError("install_python_unsupported")
        for kind, artifact, expected in raw:
            local = inputs / artifact.path.name
            local.write_bytes(artifact.read())
            base_passed = False
            for number, extra in enumerate((None, *extras)):
                if extra is not None and (not base_passed or number > _EXTRA_LIMIT):
                    result = "base_install_failed" if not base_passed else "extra_limit"
                    receipts.append(InstallReceipt(kind, artifact.sha256, extra, None, (), result))
                    continue
                work = scratch / f"{kind}-{number}"
                work.mkdir()
                environment = offline_environment(wheels, work)
                receipt = _install_one(kind, artifact, local, expected, targets, scripts, extra, work,
                                       environment, deadline, interpreter)
                if extra is None:
                    base_passed = receipt.passed
                receipts.append(receipt)
    return InstallQualification(build.subject_sha256, python_version, host, metadata.version("pip"),
                                extras, tuple(receipts), scripts)


def matrix_fact(required: Iterable[str], build: BuildReceipt, reports: Iterable[InstallQualification]) -> GateFact:
    """Qualify only declared, successful cells tied to the same exact artifact pair."""
    pins = {version.rsplit(".", 1)[0]: version for version in SOURCE_PYTHON_MATRIX}
    required_cells = set(required)
    seen = set()
    accepted = set()
    evidence = set()
    kinds = {"wheel": build.wheel.sha256, "sdist": build.sdist.sha256}
    valid = bool(required_cells) and required_cells.issubset(pins)
    scope = None
    for receipt in reports:
        cell = receipt.python.rsplit(".", 1)[0]
        if (cell not in required_cells or pins.get(cell) != receipt.python or cell in seen
                or receipt.subject_sha256 != build.subject_sha256):
            valid = False
            continue
        seen.add(cell)
        if scope is None:
            scope = (receipt.declared_extras, receipt.scripts)
        expected = {(kind, extra) for kind in kinds for extra in (None, *scope[0])}
        items = receipt.observations
        if ((receipt.declared_extras, receipt.scripts) == scope and len(items) == len(expected)
                and {(item.kind, item.extra) for item in items} == expected
                and all(receipt.completed(item) and kinds.get(item.kind) == item.artifact_sha256
                        for item in items)):
            accepted.add(cell)
        evidence.add(digest_bytes(source_json_bytes(asdict(receipt))))
    passed = valid and accepted == required_cells
    return GateFact(GateStatus.PASS if passed else GateStatus.FAIL,
                    GateReason.OK if passed else GateReason.INSTALL_MATRIX_INCOMPLETE,
                    "All declared Python cells and extras passed for these artifact digests." if passed else
                    "A declared install cell or extra lacks passing artifact-bound evidence.", tuple(sorted(evidence)))
