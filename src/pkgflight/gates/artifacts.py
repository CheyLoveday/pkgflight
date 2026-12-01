"""Reconcile observed wheel and sdist metadata with the exact source tree."""

import base64
from configparser import ConfigParser, Error as ConfigParserError
from dataclasses import asdict, dataclass
from email import policy as email_policy
from email.parser import BytesParser
from fnmatch import fnmatchcase
import hashlib
from pathlib import Path
import tomllib

from packaging.licenses import canonicalize_license_expression
from packaging.metadata import Metadata, parse_email
from packaging.requirements import Requirement
from packaging.specifiers import SpecifierSet
from packaging.tags import compatible_tags, parse_tag
from packaging.utils import canonicalize_name, parse_sdist_filename, parse_wheel_filename
from packaging.version import Version

from ..adapters.archives import ArchiveReceipt, inspect_pair
from ..adapters.builder import BuildReceipt
from ..adapters.git import read_committed_file
from ..checks import from_static
from ..config import load_repository_policy
from ..inventory import MAX_PYPROJECT_BYTES, inspect_project
from ..paths import relative_parts
from ..types import GateId, GateStatus, PkgFlightError
from .evaluate import GateFact, GateReason
from .source import SOURCE_PYTHON_MATRIX, digest_bytes, source_json_bytes


_IDENTITY_CODES = {"distribution_mismatch", "version_mismatch", "version_tag_mismatch",
                   "requires_python_mismatch", "unsupported_python", "filename_identity_mismatch"}
_TYPED = "Typing :: Typed"


@dataclass(frozen=True, slots=True)
class DistributionMetadata:
    metadata_version: str
    raw_name: str
    name: str
    raw_version: str
    version: str
    raw_requires_python: str
    requires_python: str
    raw_requirements: tuple[str, ...]
    requirements: tuple[str, ...]
    extras: tuple[str, ...]
    license_expression: str | None
    legacy_license: str | None
    license_files: tuple[str, ...]
    typed: bool


@dataclass(frozen=True, slots=True)
class MetadataIssue:
    code: str
    artifact: str


@dataclass(frozen=True, slots=True)
class ArtifactMetadataReceipt:
    source_commit: str
    subject_sha256: str
    archives: tuple[ArchiveReceipt, ArchiveReceipt]
    wheel: DistributionMetadata | None
    sdist: DistributionMetadata | None
    entry_points: tuple[tuple[str, str, str], ...]
    issues: tuple[MetadataIssue, ...]

    @property
    def passed(self) -> bool:
        return not self.issues and all(archive.passed for archive in self.archives)

    def facts(self) -> dict[GateId, GateFact]:
        content = source_json_bytes({
            "source_commit": self.source_commit, "subject_sha256": self.subject_sha256,
            "artifacts": [archive.artifact_sha256 for archive in self.archives],
            "archive_issues": [[asdict(issue) for issue in archive.issues] for archive in self.archives],
            "wheel": asdict(self.wheel) if self.wheel else None, "sdist": asdict(self.sdist) if self.sdist else None,
            "entry_points": self.entry_points, "issues": [asdict(issue) for issue in self.issues],
        })
        bound = (digest_bytes(content),)
        identity = self.wheel is not None and self.sdist is not None and not any(
            item.code in _IDENTITY_CODES for item in self.issues
        )
        return {
            GateId.G02: GateFact(GateStatus.PASS if identity else GateStatus.FAIL,
                                GateReason.OK if identity else GateReason.BUILT_IDENTITY_MISMATCH,
                                "Built identity reconciled." if identity else "Built identity could not be reconciled.",
                                bound),
            GateId.G07: GateFact(
                GateStatus.PASS if self.passed else GateStatus.FAIL,
                GateReason.OK if self.passed else GateReason.ARTIFACT_METADATA_INVALID,
                "Archive and metadata checks passed." if self.passed else "Archive or metadata checks refused.",
                bound,
            ),
        }


def _requirements(items) -> tuple[str, ...]:
    normalized = set()
    for raw in items:
        requirement = Requirement(raw)
        if requirement.url is not None:
            raise ValueError("direct runtime requirement is outside the offline profile")
        requirement.name = canonicalize_name(requirement.name)
        requirement.extras = {canonicalize_name(name) for name in requirement.extras}
        normalized.add(str(requirement))
    return tuple(sorted(normalized))


def _read_distribution(content: bytes) -> DistributionMetadata:
    raw, unknown = parse_email(content)
    if unknown:
        raise ValueError("invalid or unknown core metadata")
    parsed = Metadata.from_raw(raw, validate=True)
    if not parsed.requires_python:
        raise ValueError("Requires-Python is absent")
    return DistributionMetadata(
        parsed.metadata_version, raw["name"], canonicalize_name(parsed.name, validate=True),
        raw["version"], str(parsed.version),
        raw["requires_python"], str(parsed.requires_python), tuple(raw.get("requires_dist", ())),
        _requirements(raw.get("requires_dist", ())), tuple(sorted(parsed.provides_extra or ())),
        parsed.license_expression, parsed.license, tuple(sorted(parsed.license_files or ())),
        _TYPED in (parsed.classifiers or ()),
    )


def _entry_points(raw: bytes | None) -> tuple[tuple[str, str, str], ...]:
    if raw is None:
        return ()
    parser = ConfigParser(interpolation=None, delimiters=("=",), default_section="", empty_lines_in_values=False)
    parser.optionxform = str
    parser.read_string(raw.decode("utf-8"))
    return tuple(sorted((group, name, value) for group in parser.sections() for name, value in parser.items(group)))


def _source_entry_points(project: dict) -> tuple[tuple[str, str, str], ...]:
    entries = [(group, name, value) for group, values in project.get("entry-points", {}).items()
               for name, value in values.items()]
    for field, group in (("scripts", "console_scripts"), ("gui-scripts", "gui_scripts")):
        entries.extend((group, name, value) for name, value in project.get(field, {}).items())
    return tuple(sorted(entries))


def _source_requirements(project: dict) -> tuple[tuple[str, ...], tuple[str, ...]]:
    values = list(project.get("dependencies", ()))
    extras = project.get("optional-dependencies", {})
    for name, requirements in extras.items():
        for raw in requirements:
            requirement = Requirement(raw)
            body, _, _ = str(requirement).partition(";")
            clause = f'({requirement.marker}) and ' if requirement.marker else ""
            values.append(f'{body}; {clause}extra == "{canonicalize_name(name)}"')
    return _requirements(values), tuple(sorted(canonicalize_name(name) for name in extras))


def _filename_tags(filename: str, raw: bytes, cells: tuple[str, ...]):
    name, version, _, tags = parse_wheel_filename(filename)
    headers = BytesParser(policy=email_policy.default).parsebytes(raw, headersonly=True)
    if (headers.defects or headers.get_all("Wheel-Version") != ["1.0"]
            or headers.get_all("Root-Is-Purelib") != ["true"] or not headers.get_all("Tag")):
        raise ValueError("wheel metadata could not validate a pure wheel")
    declared = set().union(*(parse_tag(tag) for tag in headers.get_all("Tag")))
    if tags != declared or any(tag.abi != "none" or tag.platform != "any" or not tag.interpreter.startswith("py")
                               for tag in tags):
        raise ValueError("filename and pure wheel tags disagree")
    for cell in cells:
        major, minor = map(int, cell.split("."))
        if tags.isdisjoint(compatible_tags(python_version=(major, minor))):
            raise ValueError("wheel tags do not cover the declared interpreter")
    return name, str(version)


def _glob_match(parts: tuple[str, ...], pattern: tuple[str, ...]) -> bool:
    positions = {0}
    for part in pattern:
        if part == "**" and positions:
            positions = set(range(min(positions), len(parts) + 1))
        else:
            positions = {i + 1 for i in positions if i < len(parts) and fnmatchcase(parts[i], part)}
    return len(parts) in positions


def _license_expectations(project: dict, root: Path, commit: str, tracked: set[str]):
    license_value = project.get("license")
    expression = canonicalize_license_expression(license_value) if isinstance(license_value, str) else None
    legacy = None
    if isinstance(license_value, dict):
        if set(license_value) == {"text"}:
            legacy = license_value["text"]
        elif set(license_value) == {"file"}:
            legacy = read_committed_file(root, commit, license_value["file"], max_bytes=MAX_PYPROJECT_BYTES).decode()
        else:
            raise ValueError("unsupported source licence declaration")
    patterns = project.get("license-files")
    if patterns is None:
        return expression, legacy, None
    splits = tuple(relative_parts(pattern) for pattern in patterns)
    names = tuple(sorted(path for path in tracked if any(_glob_match(tuple(path.split("/")), p) for p in splits)))
    if any(not any(_glob_match(tuple(path.split("/")), p) for path in names) for p in splits):
        raise ValueError("a declared licence pattern matched no source files")
    return expression, legacy, names


def _runtime_paths(tracked: set[str], targets: tuple[str, ...]) -> tuple[set[str], dict[str, str]]:
    paths = {}
    roots = set()
    for target in targets:
        name = target.replace(".", "/")
        candidates = {f"{prefix}{name}{suffix}" for prefix in ("", "src/") for suffix in (".py", "/__init__.py")}
        matches = candidates & tracked
        if len(matches) != 1:
            raise ValueError("a declared import target has no unique source module")
        source = matches.pop()
        base = "src/" if source.startswith("src/") else ""
        paths[source.removeprefix(base)] = source
        roots.add(base + target.partition(".")[0] + "/")
    return roots, paths


def reconcile_metadata(root: Path, build: BuildReceipt) -> ArtifactMetadataReceipt:
    """Read safe archives and compare actual metadata to the commit bound by the build."""
    config = load_repository_policy(root)
    inventory = inspect_project(root)
    context = from_static(root, inventory, config)
    settings = config.policy.settings
    cells = tuple(settings["project"]["supported_python"])
    archives = inspect_pair(build, settings["artifacts"])
    wheel, sdist = archives
    sources = [{member.path: member for member in archive.members if not member.directory}
               for archive in archives]
    wheel_members, sdist_members = sources
    issues = []
    observed = []
    entries = ()
    license_hashes = {}
    try:
        if (context.source.subject_sha256 != build.subject_sha256 or inventory.commit != build.source_commit
                or inventory.changed_paths or inventory.untracked_paths):
            raise ValueError("source changed")
        project = tomllib.loads(read_committed_file(root, build.source_commit, "pyproject.toml",
                                                    max_bytes=MAX_PYPROJECT_BYTES).decode())["project"]
        if set(project.get("dynamic", ())) & {
            "dependencies", "optional-dependencies", "requires-python", "scripts", "gui-scripts",
            "entry-points", "license", "license-files", "classifiers",
        }:
            raise ValueError("source metadata is dynamic")
        tracked = set(inventory.tracked_paths)
        roots, runtime = _runtime_paths(tracked, tuple(settings["project"]["import_targets"]))
        typed_paths = {name for name in tracked if any(name.startswith(prefix) for prefix in roots)
                       and (name.endswith(".pyi") or name.endswith("/py.typed"))}
        expected_requirements, expected_extras = _source_requirements(project)
        expected_expression, expected_legacy, expected_licenses = _license_expectations(
            project, root, build.source_commit, tracked,
        )
        expected_entries = _source_entry_points(project)
    except (OSError, ValueError, KeyError, TypeError, AttributeError, PkgFlightError):
        return ArtifactMetadataReceipt(build.source_commit, build.subject_sha256, archives, None, None, (),
                                       (MetadataIssue("source_metadata_unresolved", "source"),))

    for archive, files, basename in ((wheel, wheel_members, "METADATA"), (sdist, sdist_members, "PKG-INFO")):
        member = files.get(f"{archive.metadata_root}/{basename}")
        try:
            if not archive.passed or member is None or member.metadata is None:
                raise ValueError("verified metadata is unavailable")
            item = _read_distribution(member.metadata)
            if archive.kind == "sdist" and Version(item.metadata_version) < Version("2.2"):
                raise ValueError("unsupported sdist metadata version")
        except (ValueError, KeyError, TypeError, ExceptionGroup):
            observed.append(None)
            issues.append(MetadataIssue("metadata_missing_or_invalid", archive.kind))
            continue
        observed.append(item)
        compared = (
            ("distribution_mismatch", item.name == inventory.distribution),
            ("version_mismatch", item.version == inventory.version == item.raw_version),
            ("version_tag_mismatch", inventory.tag == f"v{item.version}"),
            ("requires_python_mismatch", item.requires_python == inventory.requires_python),
            ("unsupported_python", all(
                any(version.startswith(cell + ".") and SpecifierSet(item.requires_python).contains(version)
                    for version in SOURCE_PYTHON_MATRIX) for cell in cells
            )),
            ("requirements_mismatch", (item.requirements, item.extras) == (expected_requirements, expected_extras)),
            ("license_mismatch", item.license_expression == expected_expression
             and (item.legacy_license or "").strip() == (expected_legacy or "").strip()
             and (expected_licenses is None or item.license_files == expected_licenses)),
            ("typing_claim_mismatch", item.typed == (_TYPED in project.get("classifiers", ()))),
        )
        issues.extend(MetadataIssue(code, archive.kind) for code, matches in compared if not matches)
        for path in item.license_files:
            try:
                prefix = f"{archive.metadata_root}/" + ("licenses/" if archive.kind == "wheel" else "")
                relative_parts(path)
                if path not in license_hashes:
                    raw = read_committed_file(root, build.source_commit, path, max_bytes=MAX_PYPROJECT_BYTES)
                    license_hashes[path] = base64.urlsafe_b64encode(hashlib.sha256(raw).digest()).decode().rstrip("=")
                if dict(files[prefix + path].hashes)["sha256"] != license_hashes[path]:
                    issues.append(MetadataIssue("license_file_mismatch", archive.kind))
            except (OSError, ValueError, KeyError):
                issues.append(MetadataIssue("license_file_missing", archive.kind))

    if wheel.passed and observed[0] is not None:
        try:
            path = f"{wheel.metadata_root}/entry_points.txt"
            entries = _entry_points(wheel_members[path].metadata if path in wheel_members else None)
            if entries != expected_entries:
                issues.append(MetadataIssue("entry_points_mismatch", "wheel"))
        except (ValueError, ConfigParserError):
            issues.append(MetadataIssue("entry_points_invalid", "wheel"))
        try:
            name, version = _filename_tags(build.wheel.path.name, wheel_members[f"{wheel.metadata_root}/WHEEL"].metadata,
                                           cells)
            if (name, version) != (observed[0].name, observed[0].version):
                issues.append(MetadataIssue("filename_identity_mismatch", "wheel"))
            stem, _, raw_version = wheel.metadata_root.removesuffix(".dist-info").partition("-")
            if (canonicalize_name(stem), raw_version) != (name, version):
                issues.append(MetadataIssue("dist_info_mismatch", "wheel"))
        except (ValueError, TypeError):
            issues.append(MetadataIssue("invalid_wheel_tag", "wheel"))
    if sdist.passed and observed[1] is not None:
        try:
            name, version = parse_sdist_filename(build.sdist.path.name)
            if (name, str(version)) != (observed[1].name, observed[1].version):
                raise ValueError
        except ValueError:
            issues.append(MetadataIssue("filename_identity_mismatch", "sdist"))
    if observed[0] and observed[1] and observed[0].license_files != observed[1].license_files:
        issues.append(MetadataIssue("license_mismatch", "pair"))
    for name, source in runtime.items():
        if name not in wheel_members or f"{sdist.metadata_root}/{source}" not in sdist_members:
            issues.append(MetadataIssue("runtime_member_missing", "pair"))
    expected_wheel_types = {path.removeprefix("src/") for path in typed_paths}
    observed_wheel_types = {name for name in wheel_members if any(
        name.startswith(prefix.removeprefix("src/")) for prefix in roots
    ) and name.endswith((".pyi", "/py.typed"))}
    if (expected_wheel_types != observed_wheel_types
            or any(f"{sdist.metadata_root}/{path}" not in sdist_members for path in typed_paths)
            or (_TYPED in project.get("classifiers", ()) and not any(path.endswith("/py.typed") for path in typed_paths))):
        issues.append(MetadataIssue("typing_member_mismatch", "pair"))
    if any(name.endswith((".so", ".pyd", ".dylib")) for name in wheel_members):
        issues.append(MetadataIssue("binary_runtime_member", "wheel"))
    return ArtifactMetadataReceipt(build.source_commit, build.subject_sha256, archives, *observed, entries, tuple(issues))
