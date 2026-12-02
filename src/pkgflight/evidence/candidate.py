"""Run the approved local workflow and seal its exact artifact pair."""

from dataclasses import asdict
from pathlib import Path
import signal
from tempfile import TemporaryDirectory
from urllib.parse import urlsplit

from ..adapters.builder import build_artifacts
from ..adapters.git import repository_origin
from ..adapters.installer import matrix_fact, verify_installs
from ..checks import approve_plan, execute_plan
from ..config import MAX_CONFIG_BYTES, resolved_policy_bytes
from ..gates.artifacts import reconcile_metadata
from ..gates.evaluate import GateFact, GateReason
from ..paths import read_bytes, require_new_output
from ..types import CandidateV1, DecisionStatus, ErrorCode, GateId, GateStatus, PkgFlightError
from .canonical import EvidenceError, canonical_bytes
from .checkpoint import CandidateAttempt, InterruptedCandidate, candidate_signals
from .manifest import digest, prepare_bundle, write_candidate
from .verifier import verify_candidate


_PRIVATE_ENV = {"HOME": "<isolated-home>", "TMPDIR": "<isolated-temp>",
                "PIP_FIND_LINKS": "<pinned-wheelhouse>", "PATH": "<trusted-tools>"}


def _json_value(value):
    if isinstance(value, (tuple, list)):
        return [_json_value(item) for item in value]
    if isinstance(value, dict):
        return {key: _json_value(item) for key, item in value.items()}
    return value


def _observed(body: dict, summary: str) -> tuple[GateFact, dict]:
    return (GateFact(GateStatus.PASS, GateReason.OK, summary, (digest(canonical_bytes(body)),)), body)


def _repository(root: Path, explicit: str | None) -> str:
    try:
        locator = explicit if explicit is not None else repository_origin(root)
        url = urlsplit(locator)
        if (any(character.isspace() for character in locator) or url.scheme != "https" or not url.hostname
                or url.username is not None or url.password is not None or url.query or url.fragment
                or not url.path.strip("/")):
            raise ValueError
    except (OSError, UnicodeError, ValueError) as error:
        raise EvidenceError("repository_locator_required", "$.subject.source.repository") from error
    return locator


def _source_observations(report: dict) -> dict:
    source = {row["gate_id"]: row for row in report["source_evidence"]}
    observations = {}
    for gate in report["gates"]:
        key = GateId(gate["gate_id"])
        fact = GateFact(GateStatus(gate["status"]), GateReason(gate["reason_code"]),
                        gate["summary"], tuple(gate["evidence_sha256"]))
        body = ({"commands": report["commands"], "source_sha256": report["subject_sha256"]}
                if key is GateId.G04 else source[key.value])
        observations[key] = fact, body
    return observations


def create_candidate(
    root: Path, plan: Path, approval: str | None, output: Path, wheelhouse: Path,
    *, repository: str | None = None, interpreters: tuple[Path, ...] = (),
) -> CandidateV1:
    approved = approve_plan(root, plan, approval)
    context = approved.context
    root = context.root
    require_new_output(output, root)
    locator = _repository(root, repository)
    with candidate_signals():
        attempt = CandidateAttempt(root, output, commit=context.inventory.commit, plan_sha256=digest(approved.content))
        try:
            return _qualify(approved, plan, approval, locator, attempt, wheelhouse, interpreters)
        except KeyboardInterrupt as error:
            signum = error.signum if isinstance(error, InterruptedCandidate) else signal.SIGINT
            attempt.fail(4, signum=int(signum))
            raise PkgFlightError(ErrorCode.EXECUTION_FAILED, "Candidate interrupted before qualification completed.") from error
        except Exception as error:
            if isinstance(error, PkgFlightError):
                code = {
                    ErrorCode.CONFIG_INVALID: 3, ErrorCode.ARGUMENT_INVALID: 3, ErrorCode.AUTHORITY_MISSING: 6,
                    ErrorCode.EVIDENCE_INVALID: 5, ErrorCode.ARTIFACT_INVALID: 5,
                    ErrorCode.POLICY_BLOCKED: 2, ErrorCode.SOURCE_UNRESOLVED: 2,
                }.get(error.code, 4)
            else:
                code = 2 if isinstance(error, EvidenceError) else 4
            attempt.fail(code)
            raise


def _qualify(approved, plan, approval, locator, attempt, wheelhouse, interpreters) -> CandidateV1:
    context = approved.context
    root = context.root
    source = execute_plan(approved)
    if source["decision"]["status"] != "QUALIFIED":
        raise EvidenceError("source_not_qualified")
    config = read_bytes(root, context.config.config_path, max_bytes=MAX_CONFIG_BYTES)
    policy = resolved_policy_bytes(context.config.policy)
    if digest(config) != context.config.raw_sha256 or digest(policy) != context.config.resolved_sha256:
        raise EvidenceError("source_policy_changed")
    settings = context.config.policy.settings
    with TemporaryDirectory(prefix="pkgflight-candidate-") as area:
        scratch = Path(area).resolve(strict=True)
        staged = scratch / "dist"
        attempt.enter("build")
        build = build_artifacts(root, source, staged, wheelhouse, approved=True)
        attempt.enter("archives")
        metadata = reconcile_metadata(root, build)
        if not metadata.passed or metadata.wheel is None:
            raise EvidenceError("artifact_metadata_not_qualified")
        attempt.enter("installs")
        reports = tuple(verify_installs(root, build, wheelhouse, approved=True, python_executable=python)
                        for python in (interpreters or (None,)))
        matrix = matrix_fact(settings["project"]["supported_python"], build, reports)
        if matrix.status is not GateStatus.PASS:
            raise EvidenceError("install_matrix_not_qualified")
        attempt.enter("seal")
        wheel, sdist = build.wheel, build.sdist
        if set(staged.iterdir()) != {wheel.path, sdist.path}:
            raise EvidenceError("unexpected_build_files")
        artifacts = {"wheel": (wheel.path.name, wheel.read()), "sdist": (sdist.path.name, sdist.read())}
        environment = {
            "settings": {key: _PRIVATE_ENV.get(key, value) for key, value in build.environment},
            "wheelhouse": _json_value(build.wheelhouse), "pip_version": build.pip_version,
        }
        python_invocation = ["python", *build.argv[1:-1], "<artifact-dir>"]
        subject = {
            "source": {"repository": locator, "commit": build.source_commit, "clean": True,
                       "tag": context.inventory.tag, "source_tree_sha256": build.source_tree_sha256},
            "policy": {"config_sha256": digest(config), "resolved_sha256": digest(policy), "profile": "pure-python"},
            "build": {"python": build.python, "platform": build.platform, "build_frontend": "build",
                      "build_frontend_version": build.frontend_version, "backend": build.backend,
                      "backend_version": build.backend_version, "invocation": python_invocation,
                      "environment_sha256": digest(canonical_bytes(environment))},
            "distribution": {"name": metadata.wheel.name, "version": metadata.wheel.version,
                             "requires_python": metadata.wheel.requires_python},
        }
        observed = _source_observations(source)
        observed[GateId.G05] = _observed(environment, "Pinned toolchain and build inputs observed.")
        observed[GateId.G06] = _observed(
            {"artifact_sha256": {"wheel": wheel.sha256, "sdist": sdist.sha256},
             "source_commit": build.source_commit, "wheel_from_sdist": build.wheel_from_sdist,
             "invocation": python_invocation, "stdout_sha256": build.stdout_sha256, "stderr_sha256": build.stderr_sha256},
            "One isolated build produced the reviewed sdist and wheel.",
        )
        observed[GateId.G07] = metadata.facts()[GateId.G07], {
            "artifact_sha256": {"wheel": wheel.sha256, "sdist": sdist.sha256},
            "wheel": _json_value(asdict(metadata.wheel)), "sdist": _json_value(asdict(metadata.sdist)),
            "entry_points": _json_value(metadata.entry_points),
        }
        report_rows = _json_value([asdict(report) for report in sorted(reports, key=lambda row: row.python)])
        for role, gate in (("wheel", GateId.G08), ("sdist", GateId.G09)):
            first = reports[0]
            test = next(row for row in first.observations if row.kind == role and row.extra is None)
            observed[gate] = first.facts()[gate], {"python": first.python, "install": _json_value(asdict(test))}
        observed[GateId.G10] = matrix, {"reports": report_rows}
        candidate, files = prepare_bundle(subject, config, policy, artifacts, observed)
        preview = scratch / "bundle"
        write_candidate(preview, root, candidate, files)
        attempt.enter("verify")
        verified = verify_candidate(preview, expected_id=candidate.candidate_id)
        if verified.status is not DecisionStatus.QUALIFIED or verified.witness is None:
            raise PkgFlightError(ErrorCode.EVIDENCE_INVALID, "Independent verification refused the prepared candidate.")
        approve_plan(root, plan, approval)
        attempt.enter("publish_bundle")
        write_candidate(attempt.output, root, candidate, files, verification=verified.witness)
        attempt.complete(candidate.candidate_id)
        return candidate
