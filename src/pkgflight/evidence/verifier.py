"""Read a sealed candidate offline and independently recheck its evidence."""

from contextlib import ExitStack, contextmanager
from configparser import Error as ConfigParserError
from dataclasses import asdict, dataclass
import json
import os
from pathlib import Path
import stat
from urllib.parse import urlsplit

from packaging.utils import canonicalize_name, parse_sdist_filename, parse_wheel_filename

from ..adapters.archives import inspect_archive_bytes
from ..adapters.runner import CheckCommand
from ..config import MAX_CONFIG_BYTES, QualificationStage, load_policy, required_gates, resolved_policy_bytes
from ..gates.artifacts import _entry_points, _filename_tags, _read_distribution
from ..gates.profiles import ProfilePlan, assess_commands, backend_distribution
from ..gates.registry import RULES
from ..gates.source import SOURCE_PYTHON_MATRIX
from ..paths import _directory, relative_parts, validate_paths
from ..reports import _read_command_records
from ..types import DecisionStatus, GateId, GateStatus, PkgFlightError, require_digest
from .canonical import MAX_JSON_BYTES, EvidenceError, canonical_bytes, read_json
from .checkpoint import RUN_PATH, read_run
from .manifest import (
    CONFIG_PATH, MAX_SEALED_ARTIFACT_BYTES, POLICY_PATH, PRESEAL_GATES, SEAL_PATH, VERIFY_PATH,
    candidate_id, digest, gate_subject, receipt_path, seal_witness, verification_witness,
)
from .schema import CANDIDATE, read_document


EVENT_DIRECTORY = "receipts/events"
_ALLOWED_DIRECTORIES = {"artifacts", "receipts", EVENT_DIRECTORY}
_MAX_ENTRIES = 160


class MissingEvidence(EvidenceError):
    pass


@dataclass(frozen=True, slots=True)
class VerificationResult:
    status: DecisionStatus
    candidate_id: str | None
    reason_code: str
    location: str | None = None
    witness: dict | None = None
    artifact_digests: tuple[tuple[str, str], ...] = ()

    def to_dict(self) -> dict:
        return {"schema_version": "pkgflight-verification/v1", "status": self.status.value,
                "candidate_id": self.candidate_id, "reason_code": self.reason_code,
                "location": self.location, "witness": self.witness}


class _BundleReader:
    def __init__(self, descriptor: int) -> None:
        self.descriptor = descriptor

    @contextmanager
    def _open_dir(self, parts):
        with ExitStack() as stack:
            current = self.descriptor
            for part in parts:
                current = os.open(part, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW, dir_fd=current)
                stack.callback(os.close, current)
            yield current

    def read(self, path: str, limit: int = MAX_JSON_BYTES) -> bytes:
        parts = relative_parts(path)
        try:
            with self._open_dir(parts[:-1]) as directory:
                descriptor = os.open(parts[-1], os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK, dir_fd=directory)
                with os.fdopen(descriptor, "rb") as stream:
                    info = os.fstat(stream.fileno())
                    if not stat.S_ISREG(info.st_mode) or info.st_nlink != 1:
                        raise EvidenceError("unsafe_bundle_member", path)
                    data = stream.read(limit + 1)
        except FileNotFoundError as error:
            raise MissingEvidence("missing_evidence", path) from error
        if len(data) > limit:
            raise EvidenceError("evidence_size_limit", path)
        return data

    def inventory(self) -> set[str]:
        files = set()
        paths = []

        def walk(directory: int, path: str) -> None:
            with os.scandir(directory) as entries:
                for entry in entries:
                    relative = f"{path}/{entry.name}" if path else entry.name
                    paths.append(relative)
                    if len(paths) > _MAX_ENTRIES:
                        raise EvidenceError("bundle_entry_limit")
                    kind = entry.stat(follow_symlinks=False)
                    if stat.S_ISDIR(kind.st_mode):
                        if relative not in _ALLOWED_DIRECTORIES:
                            raise EvidenceError("unexpected_bundle_directory")
                        with self._open_dir(relative_parts(relative)) as child:
                            walk(child, relative)
                    elif not stat.S_ISREG(kind.st_mode) or kind.st_nlink != 1:
                        raise EvidenceError("unsafe_bundle_member")
                    else:
                        files.add(relative)

        walk(self.descriptor, "")
        validate_paths(paths)
        return files


def _expect(ok: bool, code: str, location: str) -> None:
    if not ok:
        raise EvidenceError(code, location)


def read_checkpoint(root: Path) -> dict | None:
    """Read the optional operational journal. It confers no qualification."""
    try:
        with _directory(Path(os.path.abspath(root))) as descriptor:
            return read_run(_BundleReader(descriptor).read(RUN_PATH))
    except (OSError, ValueError):
        pass
    return None


def _gate_records(reader: _BundleReader, subject: dict) -> tuple[dict, set[str], list[str]]:
    expected = [gate.value for gate in PRESEAL_GATES]
    binding = gate_subject(subject)
    _expect([gate["gate_id"] for gate in subject["gates"]] == expected, "gate_closure", "$.subject.gates")
    observations, paths, negative = {}, set(), []
    for gate in subject["gates"]:
        key = gate["gate_id"]
        _expect(gate["required"] is True and gate["rule_revision"] == RULES[GateId(key)].revision
                and gate["subject_sha256"] == binding, "gate_binding", key)
        checksums = gate["evidence_sha256"]
        if not checksums:
            raise MissingEvidence("missing_gate_receipt", key)
        _expect(len(checksums) == 1, "gate_receipt_count", key)
        path = receipt_path(checksums[0])
        data = reader.read(path)
        _expect(digest(data) == checksums[0], "gate_receipt_digest", key)
        record = read_json(data, require_canonical=True)
        keys = ("gate_id", "rule_revision", "subject_sha256", "status", "reason_code", "summary")
        _expect(set(record) == {*keys, "schema_version", "upstream_sha256", "observation"}
                and record["schema_version"] == "pkgflight-gate-evidence/v1"
                and all(record[field] == gate[field] for field in keys)
                and isinstance(record["observation"], dict) and isinstance(record["upstream_sha256"], list),
                "gate_receipt_binding", key)
        upstream = record["upstream_sha256"]
        _expect(bool(upstream) and upstream == sorted(set(upstream))
                and all(require_digest(checksum) for checksum in upstream), "gate_upstream_digest", key)
        if gate["status"] != "pass":
            negative.append(key)
        else:
            _expect(gate["reason_code"] == "OK", "gate_status_mismatch", key)
        observations[key] = record
        paths.add(path)
    return observations, paths, negative


def _source_records(records: dict, source: dict, claim: dict, distribution: dict, policy) -> str:
    source_value = {"schema_version": "pkgflight-source-subject/v1", "commit": source["commit"],
                    "tag": source["tag"], "tag_commit": source["commit"],
                    "raw_policy_sha256": claim["config_sha256"], "resolved_policy_sha256": claim["resolved_sha256"]}
    checksum = digest(canonical_bytes(source_value))
    bodies = {}
    for key in ("G00", "G01", "G02", "G03"):
        record = records[key]
        data = record["observation"]
        _expect(data["schema_version"] == "pkgflight-source-evidence/v1" and data["gate_id"] == key
                and data["subject_sha256"] == checksum and data["reason_code"] == "OK"
                and record["upstream_sha256"] == [digest(canonical_bytes(data))], "source_receipt_binding", key)
        bodies[key] = data["observation"]
    _expect(bodies["G00"] == source_value | {"config_path": "pkgflight.toml"}, "policy_evidence", "G00")
    _expect(bodies["G01"] == {"commit": source["commit"], "tag_commit": source["commit"], "detached": False,
                             "changed_paths": [], "untracked_paths": []}, "source_clean_evidence", "G01")
    identity = bodies["G02"]
    _expect(identity["distribution"] == distribution["name"] and identity["version"] == distribution["version"]
            and identity["requires_python"] == distribution["requires_python"] and identity["tag"] == source["tag"]
            and tuple(identity["supported_python"]) == policy.settings["project"]["supported_python"],
            "source_identity_evidence", "G02")
    paths = bodies["G03"]
    _expect(isinstance(paths["tracked_paths"], list) and "pyproject.toml" in validate_paths(paths["tracked_paths"])
            and paths["unsafe_paths"] == [] and paths["path_validation_error"] is None, "source_path_evidence", "G03")
    data = records["G04"]["observation"]
    commands = tuple(CheckCommand(row["id"], tuple(row["argv"]), row["timeout_seconds"], row["required"])
                     for row in policy.settings["checks"]["commands"])
    profile = ProfilePlan(QualificationStage.SOURCE, required_gates(policy, QualificationStage.SOURCE),
                          commands, policy.warnings_as_errors, None)
    ran = _read_command_records(data["commands"], profile)
    digests = sorted(digest(canonical_bytes(command)) for command in data["commands"])
    _expect(data["source_sha256"] == checksum and len(ran) == len(commands)
            and assess_commands(profile, ran).gate_fact.status is GateStatus.PASS
            and digests == records["G04"]["upstream_sha256"], "command_evidence", "G04")
    return checksum


def _build_records(records: dict, subject: dict, artifacts: dict) -> None:
    toolchain = records["G05"]["observation"]
    build = subject["build"]
    wheels = toolchain["wheelhouse"]
    _expect(digest(canonical_bytes(toolchain)) == build["environment_sha256"] and bool(wheels)
            and bool(toolchain["pip_version"]) and toolchain["settings"]["PIP_NO_INDEX"] == "1",
            "build_environment_evidence", "G05")
    wheel_versions = set()
    for filename, checksum in wheels:
        _expect(len(relative_parts(filename)) == 1 and bool(require_digest(checksum)),
                "build_wheelhouse_evidence", "G05")
        name, version, *_ = parse_wheel_filename(filename)
        wheel_versions.add((name, str(version)))
    backend = backend_distribution(build["backend"])
    _expect(build["build_frontend"] == "build" and build["build_frontend_version"] == "1.3.0"
            and (backend, build["backend_version"]) in wheel_versions
            and records["G02"]["observation"]["observation"]["backend"] == build["backend"],
            "build_toolchain_binding", "G05")
    invocation = ["python", "-I", "-m", "build", "--outdir", "<artifact-dir>"]
    ran = records["G06"]["observation"]
    _expect(ran["source_commit"] == subject["source"]["commit"] and ran["wheel_from_sdist"] is True
            and ran["invocation"] == build["invocation"] == invocation
            and ran["artifact_sha256"] == artifacts
            and bool(require_digest(ran["stdout_sha256"])) and bool(require_digest(ran["stderr_sha256"])),
            "build_artifact_evidence", "G06")


def _artifact_bytes(reader: _BundleReader, subject: dict, policy) -> dict:
    limit = min(policy.settings["artifacts"]["max_archive_bytes"], MAX_SEALED_ARTIFACT_BYTES)
    artifacts = {}
    for item in subject["artifacts"]:
        data = reader.read(item["path"], limit)
        _expect((len(data), digest(data)) == (item["size_bytes"], item["sha256"]), "artifact_digest", item["path"])
        artifacts[item["role"]] = item, data
    return artifacts


def _artifact_records(artifacts: dict, subject: dict, policy, record: dict) -> tuple[dict, tuple, tuple]:
    distribution = subject["distribution"]
    scripts, extras = (), ()
    hashes = {}
    for kind, (item, data) in artifacts.items():
        filename = item["filename"]
        parser = parse_wheel_filename if kind == "wheel" else parse_sdist_filename
        name, version, *_ = parser(filename)
        _expect((name, str(version)) == (distribution["name"], distribution["version"]),
                "artifact_identity", item["path"])
        settings = policy.settings["artifacts"]
        hashes[kind] = item["sha256"]
        archive = inspect_archive_bytes(data, filename, kind, settings)
        _expect(archive.passed, "unsafe_archive", item["path"])
        members = {member.path: member.metadata for member in archive.members if member.metadata is not None}
        path = f"{archive.metadata_root}/" + ("METADATA" if kind == "wheel" else "PKG-INFO")
        measured = _read_distribution(members[path])
        _expect((measured.name, measured.version, measured.requires_python)
                == (distribution["name"], distribution["version"], distribution["requires_python"])
                and json.loads(json.dumps(asdict(measured))) == record[kind], "built_metadata_evidence", kind)
        if kind == "wheel":
            wheel_metadata = members[f"{archive.metadata_root}/WHEEL"]
            _expect(_filename_tags(filename, wheel_metadata, policy.settings["project"]["supported_python"])
                    == (distribution["name"], distribution["version"]), "wheel_tag_evidence", item["path"])
            raw = members.get(f"{archive.metadata_root}/entry_points.txt")
            entries = _entry_points(raw)
            _expect([list(row) for row in entries] == record["entry_points"], "entry_point_evidence", "G07")
            scripts = tuple(name for group, name, _ in entries if group in ("console_scripts", "gui_scripts"))
            extras = measured.extras
    _expect(record["artifact_sha256"] == hashes, "archive_binding", "G07")
    return hashes, scripts, extras


def _install(row: dict, hashes: dict, scripts: tuple, distribution: dict, targets: tuple) -> None:
    kind, installed = row["kind"], row["installed"]
    names = ("venv", "install", "pip_check", "import", *(f"cli:{name}" for name in scripts))
    steps = row["steps"]
    _expect(row["result"] == "passed" and hashes[kind] == row["artifact_sha256"]
            and canonicalize_name(installed["name"], validate=True) == distribution["name"]
            and installed["version"] == distribution["version"]
            and installed["requires_python"] == distribution["requires_python"]
            and tuple(item[0] for item in installed["imports"]) == targets
            and all(relative_parts(item[1]) for item in installed["imports"])
            and tuple(step["step"] for step in steps) == names
            and all(step["result"] == "passed" and type(step["exit_code"]) is int and step["exit_code"] == 0
                    and require_digest(step["stdout_sha256"]) and require_digest(step["stderr_sha256"]) for step in steps),
            "installed_evidence", "G10")


def _matrix(records: dict, source_sha: str, hashes: dict, scripts: tuple, extras: tuple,
            distribution: dict, policy) -> None:
    pins = {version.rsplit(".", 1)[0]: version for version in SOURCE_PYTHON_MATRIX}
    cells = sorted(pins[cell] for cell in policy.settings["project"]["supported_python"])
    targets = policy.settings["project"]["import_targets"]
    reports = records["G10"]["observation"]["reports"]
    _expect([item["python"] for item in reports] == cells, "install_matrix_cells", "G10")
    bases = {}
    expected = {(kind, extra) for kind in hashes for extra in (None, *extras)}
    for report in reports:
        rows = report["observations"]
        _expect(report["subject_sha256"] == source_sha and tuple(report["scripts"]) == scripts
                and tuple(report["declared_extras"]) == extras and len(rows) == len(expected)
                and {(row["kind"], row["extra"]) for row in rows} == expected, "install_matrix_binding", "G10")
        for row in rows:
            _install(row, hashes, scripts, distribution, targets)
            if row["extra"] is None:
                bases[report["python"], row["kind"]] = row
    for key, kind in (("G08", "wheel"), ("G09", "sdist")):
        item = records[key]["observation"]
        _expect(bases[item["python"], kind] == item["install"], "installed_base_binding", key)


def verify_candidate(root: Path, *, expected_id: str | None = None) -> VerificationResult:
    observed_id = None
    try:
        with _directory(Path(os.path.abspath(root))) as descriptor:
            reader = _BundleReader(descriptor)
            raw_manifest = reader.read("candidate.json")
            manifest = read_document(raw_manifest, CANDIDATE, require_canonical=True)
            subject = manifest["subject"]
            observed_id = manifest["candidate_id"]
            _expect(candidate_id(subject) == observed_id and (expected_id is None or expected_id == observed_id),
                    "candidate_id_mismatch", "candidate.json")
            paths = reader.inventory()
            raw = reader.read(CONFIG_PATH, MAX_CONFIG_BYTES)
            resolved = reader.read(POLICY_PATH)
            policy = load_policy(raw)
            claim, source, distribution = subject["policy"], subject["source"], subject["distribution"]
            locator = urlsplit(source["repository"])
            _expect(locator.scheme == "https" and bool(locator.hostname) and bool(locator.path.strip("/"))
                    and locator.username is None and locator.password is None and not locator.query
                    and not locator.fragment and not any(char.isspace() for char in source["repository"]),
                    "repository_locator", "$.subject.source.repository")
            _expect(digest(raw) == claim["config_sha256"] and digest(resolved) == claim["resolved_sha256"]
                    and resolved == resolved_policy_bytes(policy) and policy.profile == claim["profile"]
                    and policy.settings["project"]["distribution"] == distribution["name"]
                    and source["tag"] == "v" + distribution["version"], "policy_or_source_binding", POLICY_PATH)
            seal = read_json(reader.read(SEAL_PATH), require_canonical=True)
            _expect(seal == seal_witness(manifest), "seal_witness_mismatch", SEAL_PATH)
            artifacts = _artifact_bytes(reader, subject, policy)
            records, evidence_paths, negative = _gate_records(reader, subject)
            expected = {"candidate.json", CONFIG_PATH, POLICY_PATH, SEAL_PATH, *evidence_paths,
                        *(item["path"] for item in subject["artifacts"])}
            sealed_paths = {path for path in paths if not path.startswith(EVENT_DIRECTORY + "/")}
            _expect(not sealed_paths - expected - {RUN_PATH, VERIFY_PATH}, "unexpected_bundle_file", "$")
            if expected - sealed_paths:
                raise MissingEvidence("missing_evidence", min(expected - sealed_paths))
            if negative:
                return VerificationResult(DecisionStatus.BLOCKED, observed_id, "negative_gate", negative[0])
            source_sha = _source_records(records, source, claim, distribution, policy)
            roles, scripts, extras = _artifact_records(artifacts, subject, policy, records["G07"]["observation"])
            _build_records(records, subject, roles)
            _matrix(records, source_sha, roles, scripts, extras, distribution, policy)
            witness = verification_witness(manifest)
            if VERIFY_PATH in paths:
                _expect(read_json(reader.read(VERIFY_PATH), require_canonical=True) == witness,
                        "verification_witness_mismatch", VERIFY_PATH)
    except (FileNotFoundError, MissingEvidence) as error:
        return VerificationResult(DecisionStatus.INCOMPLETE, observed_id, "missing_evidence",
                                  getattr(error, "location", "candidate.json"))
    except EvidenceError as error:
        return VerificationResult(DecisionStatus.INVALID, observed_id, error.code, error.location)
    except (OSError, ValueError, TypeError, KeyError, RuntimeError, PkgFlightError, ExceptionGroup, ConfigParserError):
        return VerificationResult(DecisionStatus.INVALID, observed_id, "invalid_candidate_evidence")
    return VerificationResult(DecisionStatus.QUALIFIED, observed_id, "verified", witness=witness,
                              artifact_digests=tuple(sorted(roles.items())))
