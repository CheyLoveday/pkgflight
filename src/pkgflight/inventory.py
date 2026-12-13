"""Inspect Python metadata and Git facts without importing the target project."""

from pathlib import Path
import re
import tomllib

from packaging.specifiers import SpecifierSet

from .adapters.git import GitFacts, GitObservationError, inspect_git
from .paths import UnsafePathError, read_bytes
from .types import ErrorCode, FindingV1, InventoryV1, normalize_distribution_name, normalize_version


MAX_PYPROJECT_BYTES = 1024 * 1024


def _table(document: dict, name: str) -> dict:
    value = document.get(name, {})
    return value if isinstance(value, dict) else {}


def _hatch_literal(root: Path, document: dict, tracked: tuple[str, ...]) -> str:
    """Read the narrow Hatch regex layout without evaluating project code."""
    backend = _table(document, "build-system")
    hatch = _table(_table(document, "tool"), "hatch")
    version = _table(hatch, "version")
    path = version.get("path")
    if (
        backend != {"build-backend": "hatchling.build", "requires": ["hatchling==1.31.0"]}
        or set(version) != {"path"}
        or not isinstance(path, str)
        or not re.fullmatch(r"src/[A-Za-z_]\w*/__about__\.py", path, re.ASCII)
        or path not in tracked
    ):
        raise ValueError("unreviewed Hatch version configuration")
    content = read_bytes(root, path, max_bytes=4096).decode("utf-8")
    match = re.fullmatch(
        r'(?:"""[^"\r\n]*"""\r?\n)?[\r\n]*'
        r'__version__ *= *"([0-9]+\.[0-9]+\.[0-9]+)"[ \r\n]*',
        content,
    )
    if not match or match[1] != normalize_version(match[1]):
        raise ValueError("expected one canonical Hatch version literal")
    return match[1]


def _static_metadata(root: Path) -> tuple[dict, list[FindingV1]]:
    name = "pyproject.toml"
    try:
        document = tomllib.loads(read_bytes(root, name, max_bytes=MAX_PYPROJECT_BYTES).decode("utf-8"))
    except FileNotFoundError:
        return {}, [FindingV1(ErrorCode.CONFIG_INVALID, "pyproject.toml is missing.", name)]
    except (OSError, UnsafePathError, UnicodeDecodeError, tomllib.TOMLDecodeError):
        return {}, [FindingV1(ErrorCode.CONFIG_INVALID, "pyproject.toml cannot be parsed safely.", name)]

    metadata = {}
    findings = []

    def invalid(message: str) -> None:
        findings.append(FindingV1(ErrorCode.CONFIG_INVALID, message, name))

    project = _table(document, "project")
    try:
        metadata["distribution"] = normalize_distribution_name(project["name"])
        metadata["raw_distribution"] = project["name"]
    except (KeyError, ValueError, TypeError):
        invalid("A valid project distribution name is required.")
    dynamic = project.get("dynamic", [])
    if dynamic == ["version"] and "version" not in project:
        try:
            value = _hatch_literal(root, document, inspect_git(root, None).tracked_paths)
        except (GitObservationError, OSError, UnsafePathError, ValueError, TypeError):
            invalid("Unsupported dynamic version or untracked version file.")
        else:
            metadata["version"] = metadata["raw_version"] = value
            metadata["hatch_version_path"] = document["tool"]["hatch"]["version"]["path"]
    elif not isinstance(dynamic, list) or "version" in dynamic:
        invalid("A static project version is required; dynamic version is unsupported.")
    else:
        try:
            metadata["version"] = normalize_version(project["version"])
            metadata["raw_version"] = project["version"]
        except (KeyError, ValueError, TypeError):
            invalid("The project version is missing or is not valid PEP 440 metadata.")
    requires_python = project.get("requires-python")
    if isinstance(requires_python, str) and requires_python:
        try:
            metadata["requires_python"] = str(SpecifierSet(requires_python))
        except ValueError:
            invalid("requires-python is not a valid version specifier.")
    else:
        invalid("A static requires-python specifier is required.")
    scripts = project.get("scripts", {})
    if isinstance(scripts, dict) and all(key and isinstance(value, str) and value for key, value in scripts.items()):
        metadata["scripts"] = tuple(sorted(scripts.items()))
    else:
        invalid("Project scripts must be a table of static entry points.")
    backend = _table(document, "build-system")
    if isinstance(backend.get("build-backend"), str) and backend["build-backend"]:
        metadata["build_backend"] = backend["build-backend"]
    else:
        invalid("An explicit PEP 517 build backend is required.")
    requirements = backend.get("requires")
    if isinstance(requirements, list) and all(isinstance(value, str) and value for value in requirements):
        metadata["build_requires"] = tuple(requirements)
    else:
        invalid("Build requirements must be a list of strings.")
    backend_path = backend.get("backend-path", [])
    if isinstance(backend_path, list) and all(isinstance(value, str) and value for value in backend_path):
        metadata["backend_path"] = tuple(backend_path)
    else:
        invalid("Backend path must be a list of strings.")
    setuptools = _table(_table(document, "tool"), "setuptools")
    metadata["binary_extension_declared"] = bool(setuptools.get("ext-modules"))
    return metadata, findings


def inspect_project(root: Path) -> InventoryV1:
    try:
        root = root.resolve(strict=True)
    except (OSError, RuntimeError, ValueError):
        return InventoryV1(findings=(
            FindingV1(ErrorCode.SOURCE_UNRESOLVED, "The project root cannot be resolved."),
        ))
    metadata, findings = _static_metadata(root)
    expected_tag = f"v{metadata['version']}" if "version" in metadata else None
    try:
        facts = inspect_git(root, expected_tag)
    except GitObservationError as error:
        facts = GitFacts()
        findings.append(FindingV1(ErrorCode.SOURCE_UNRESOLVED, str(error)))
    except (OSError, ValueError):
        facts = GitFacts()
        findings.append(FindingV1(ErrorCode.SOURCE_UNRESOLVED, "Git facts could not be observed safely."))
    else:
        findings.extend(facts.findings)
        if facts.commit is None or facts.detached:
            findings.append(FindingV1(ErrorCode.SOURCE_UNRESOLVED, "Git source is unresolved or detached."))
        if facts.changed_paths or facts.untracked_paths:
            findings.append(FindingV1(ErrorCode.SOURCE_UNRESOLVED, "Git source contains uncommitted paths."))
        if expected_tag is not None and (facts.tag_commit is None or facts.tag_commit != facts.commit):
            findings.append(FindingV1(ErrorCode.SOURCE_UNRESOLVED, "The expected version tag does not bind HEAD."))
    layout = tuple(
        path.removesuffix("/__init__.py") for path in facts.tracked_paths if path.endswith("/__init__.py")
    )
    return InventoryV1(
        **metadata, package_layout=layout, commit=facts.commit, detached=facts.detached,
        tag=expected_tag, tag_commit=facts.tag_commit, tracked_paths=facts.tracked_paths,
        changed_paths=facts.changed_paths, untracked_paths=facts.untracked_paths, findings=tuple(findings),
    )
