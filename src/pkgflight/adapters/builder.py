"""Build one artifact pair from a qualified, explicitly approved source."""

from dataclasses import dataclass
from importlib import metadata
import os
from pathlib import Path
import platform
import subprocess
import sys
from tempfile import TemporaryDirectory
from time import monotonic

from packaging.requirements import Requirement
from packaging.utils import canonicalize_name, parse_wheel_filename
from packaging.version import Version

from ..checks import CheckContext, from_static
from ..config import QualificationStage, load_repository_policy
from ..gates.profiles import backend_distribution
from ..gates.source import digest_bytes
from ..inventory import inspect_project
from ..paths import publish_new_output, read_bytes, require_new_output
from ..reports import recheck_report
from ..types import DecisionStatus, InventoryV1, PkgFlightError
from .git import copy_committed_source
from .runner import OutputLimit, run_process


MAX_ARTIFACT_BYTES = 64 * 1024 * 1024
_WHEELHOUSE_BYTES = 256 * 1024 * 1024
_WHEELHOUSE_FILES = 128
_BUILD_OUTPUT_BYTES = 2 * 1024 * 1024


class BuildError(ValueError):
    def __init__(self, reason: str, exit_code: int | None = None) -> None:
        super().__init__(reason)
        self.reason = reason
        self.exit_code = exit_code


@dataclass(frozen=True, slots=True)
class ArtifactFile:
    path: Path
    size: int
    sha256: str

    def read(self, *, max_bytes: int = MAX_ARTIFACT_BYTES) -> bytes:
        content = read_bytes(self.path.parent, self.path.name, max_bytes=max_bytes)
        if len(content) != self.size or digest_bytes(content) != self.sha256:
            raise BuildError("artifact_changed")
        return content


@dataclass(frozen=True, slots=True)
class BuildReceipt:
    source_commit: str
    source_tree_sha256: str
    subject_sha256: str
    argv: tuple[str, ...]
    environment: tuple[tuple[str, str], ...]
    python: str
    platform: str
    frontend_version: str
    pip_version: str
    backend: str
    backend_version: str
    wheel_from_sdist: bool
    wheelhouse: tuple[tuple[str, str], ...]
    wheel: ArtifactFile
    sdist: ArtifactFile
    stdout_sha256: str
    stderr_sha256: str


def _source(root: Path, report: dict) -> CheckContext:
    try:
        context = from_static(root, inspect_project(root), load_repository_policy(root))
        decision = recheck_report(report, context.config, context.source, context.profile)
    except (OSError, RuntimeError, ValueError, PkgFlightError) as error:
        raise BuildError("source_unqualified_or_changed") from error
    if (context.profile.stage is not QualificationStage.SOURCE or context.inventory.commit is None
            or decision.status is not DecisionStatus.QUALIFIED):
        raise BuildError("source_unqualified_or_changed")
    return context


def snapshot_wheelhouse(
    source: Path, target: Path,
) -> tuple[dict[str, Version], tuple[tuple[str, str], ...]]:
    """Copy trusted local wheels so package resolution uses the recorded bytes."""
    target.mkdir(mode=0o700)
    versions: dict[str, Version] = {}
    observed = []
    remaining = _WHEELHOUSE_BYTES
    try:
        with os.scandir(source) as entries:
            for entry in entries:
                if len(observed) >= _WHEELHOUSE_FILES or remaining < 1:
                    raise BuildError("wheelhouse_limit")
                name, version, _, _ = parse_wheel_filename(entry.name)
                if versions.setdefault(name, version) != version:
                    raise BuildError("wheelhouse_multiple_versions")
                wheel = read_bytes(source, entry.name, max_bytes=min(MAX_ARTIFACT_BYTES, remaining))
                remaining -= len(wheel)
                (target / entry.name).write_bytes(wheel)
                observed.append((entry.name, digest_bytes(wheel)))
    except BuildError:
        raise
    except (OSError, RuntimeError, ValueError) as error:
        raise BuildError("wheelhouse_invalid") from error
    return versions, tuple(sorted(observed))


def offline_environment(wheels: Path, scratch: Path) -> dict[str, str]:
    home = scratch / "home"
    home.mkdir(mode=0o700)
    return {
        "PATH": os.pathsep.join((str(Path(sys.executable).parent), os.defpath)),
        "HOME": str(home), "TMPDIR": str(scratch), "LANG": "C.UTF-8", "TZ": "UTC",
        "PYTHONNOUSERSITE": "1", "PYTHONDONTWRITEBYTECODE": "1",
        "PIP_NO_INDEX": "1", "PIP_FIND_LINKS": wheels.as_uri(), "PIP_ONLY_BINARY": ":all:",
        "PIP_CONFIG_FILE": os.devnull, "PIP_DISABLE_PIP_VERSION_CHECK": "1", "PIP_NO_CACHE_DIR": "1",
    }


def _backend_pin(inventory: InventoryV1, versions: dict[str, Version]) -> str:
    expected = backend_distribution(inventory.build_backend)
    pinned = {}
    try:
        for raw in inventory.build_requires:
            requirement = Requirement(raw)
            pins = tuple(requirement.specifier)
            if (requirement.url or len(pins) != 1 or pins[0].operator != "==" or "*" in pins[0].version):
                raise BuildError("backend_requirement_unpinned")
            if requirement.marker and not requirement.marker.evaluate():
                continue
            pin = Version(pins[0].version)
            name = canonicalize_name(requirement.name)
            if versions.get(name) != pin:
                raise BuildError("backend_pin_unavailable")
            pinned[name] = pin
    except BuildError:
        raise
    except ValueError as error:
        raise BuildError("backend_requirement_invalid") from error
    if expected not in pinned:
        raise BuildError("backend_pin_unavailable")
    return str(pinned[expected])


def _built_files(directory: Path, limit: int) -> tuple[str, str, dict[str, bytes]]:
    with os.scandir(directory) as entries:
        names = [entry.name for _, entry in zip(range(3), entries)]
    wheel = next((name for name in names if name.endswith(".whl")), None)
    sdist = next((name for name in names if name.endswith(".tar.gz")), None)
    if len(names) != 2 or wheel is None or sdist is None:
        raise BuildError("unexpected_build_outputs")
    return wheel, sdist, {name: read_bytes(directory, name, max_bytes=limit) for name in (wheel, sdist)}


def build_artifacts(
    root: Path, report: dict, output: Path, wheelhouse: Path, *, approved: bool,
    frontend_version: str = "1.3.0", timeout_seconds: int = 120, source_date_epoch: int | None = None,
) -> BuildReceipt:
    """Invoke the pinned frontend once. Return only after both exact artifacts are written."""
    if approved is not True:
        raise BuildError("build_not_approved")
    if type(timeout_seconds) is not int or not 1 <= timeout_seconds <= 3600:
        raise BuildError("invalid_build_timeout")
    if source_date_epoch is not None and (type(source_date_epoch) is not int or source_date_epoch < 0):
        raise BuildError("invalid_source_date_epoch")
    try:
        root = root.resolve(strict=True)
        output = Path(os.path.abspath(output))
        require_new_output(output, root)
    except (OSError, RuntimeError, ValueError) as error:
        raise BuildError("output_not_new_or_safe") from error
    context = _source(root, report)
    inventory = context.inventory
    assert inventory.commit is not None and inventory.build_backend is not None
    try:
        if metadata.version("build") != frontend_version:
            raise BuildError("frontend_pin_unavailable")
        pip_version = metadata.version("pip")
    except metadata.PackageNotFoundError as error:
        raise BuildError("frontend_pin_unavailable") from error

    with TemporaryDirectory(prefix="pkgflight-build-") as area:
        scratch = Path(area).resolve(strict=True)
        source, dist, wheels = (scratch / name for name in ("source", "dist", "wheels"))
        versions, wheel_inputs = snapshot_wheelhouse(wheelhouse, wheels)
        backend_version = _backend_pin(inventory, versions)
        environment = offline_environment(wheels, scratch)
        if source_date_epoch is not None:
            environment["SOURCE_DATE_EPOCH"] = str(source_date_epoch)
        dist.mkdir(mode=0o700)
        try:
            tree = copy_committed_source(root, inventory.commit, source)
        except (OSError, RuntimeError, ValueError) as error:
            raise BuildError("source_snapshot_failed") from error
        _source(root, report)
        argv = (sys.executable, "-I", "-m", "build", "--outdir", str(dist))
        try:
            streams, exit_code = run_process(argv, source, environment, deadline=monotonic() + timeout_seconds,
                                             max_output_bytes=_BUILD_OUTPUT_BYTES)
        except (TimeoutError, subprocess.TimeoutExpired) as error:
            raise BuildError("build_timeout") from error
        except OutputLimit as error:
            raise BuildError("build_output_limit") from error
        except OSError as error:
            raise BuildError("build_execution_error") from error
        if exit_code:
            raise BuildError("build_failed", exit_code)
        if not any(b"Building wheel from sdist" in stream for stream in streams.values()):
            raise BuildError("wheel_from_sdist_not_observed")
        _source(root, report)
        limit = min(MAX_ARTIFACT_BYTES, context.config.policy.settings["artifacts"]["max_archive_bytes"])
        try:
            wheel, sdist, content = _built_files(dist, limit)
            publish_new_output(output, root, content)
        except BuildError:
            raise
        except (OSError, RuntimeError, ValueError) as error:
            raise BuildError("artifact_output_invalid") from error
        artifacts = {name: ArtifactFile(output / name, len(data), digest_bytes(data))
                     for name, data in content.items()}
    return BuildReceipt(
        inventory.commit, tree, context.source.subject_sha256, argv, tuple(sorted(environment.items())),
        platform.python_version(), platform.platform(), frontend_version, pip_version, inventory.build_backend,
        backend_version, True, wheel_inputs, artifacts[wheel], artifacts[sdist],
        digest_bytes(streams["stdout"]), digest_bytes(streams["stderr"]),
    )
