"""Command services and filesystem preflight for explicit CLI output."""

from argparse import Namespace
from dataclasses import dataclass
from importlib.util import find_spec
import os
import stat

from . import reports
from .types import DecisionStatus, ErrorCode, FindingV1, PkgFlightError


@dataclass(frozen=True)
class CommandResult:
    text: str
    document: dict
    exit_code: int = 0


def preflight_output(args: Namespace) -> None:
    path = getattr(args, "output", None)
    if path is None:
        return
    try:
        if path.is_symlink() or path.resolve().is_relative_to(args.repo.resolve()):
            raise PkgFlightError(ErrorCode.AUTHORITY_MISSING, "Output must be outside the source tree.")
        if path.exists():
            if not args.replace_output:
                raise PkgFlightError(ErrorCode.POLICY_BLOCKED, "Output already exists.")
            expected_type = stat.S_ISDIR if args.output_directory else stat.S_ISREG
            if not expected_type(path.stat().st_mode):
                raise PkgFlightError(ErrorCode.POLICY_BLOCKED, "Existing output has the wrong type.")
        if not path.parent.is_dir() or not os.access(path.parent, os.W_OK | os.X_OK):
            raise PkgFlightError(ErrorCode.EXECUTION_FAILED, "Output parent is missing or unwritable.")
    except (OSError, RuntimeError, ValueError) as error:
        raise PkgFlightError(ErrorCode.EXECUTION_FAILED, "Output path could not be resolved.") from error


def unimplemented(args: Namespace) -> CommandResult:
    raise PkgFlightError(ErrorCode.NOT_IMPLEMENTED, f"{args.command} is not available yet.")


def inspect_project(args: Namespace) -> CommandResult:
    return _static_inspection(args, load_config=False)


def doctor(args: Namespace) -> CommandResult:
    return _static_inspection(args, load_config=True)


def _emit_file(args: Namespace, path, payload: bytes, *, replace: bool) -> None:
    from .paths import UnsafePathError, write_output

    try:
        write_output(path, args.repo, payload, replace=replace)
    except FileExistsError as error:
        raise PkgFlightError(ErrorCode.POLICY_BLOCKED, "Output already exists.") from error
    except UnsafePathError as error:
        raise PkgFlightError(ErrorCode.AUTHORITY_MISSING, "Output crosses a protected path boundary.") from error
    except OSError as error:
        raise PkgFlightError(
            ErrorCode.EXECUTION_FAILED, "Cannot write the report. Use a physical, writable output path.",
        ) from error


_DECISION_EXITS = {
    DecisionStatus.QUALIFIED: 0, DecisionStatus.BLOCKED: 2,
    DecisionStatus.INCOMPLETE: 4, DecisionStatus.INVALID: 5,
}


def check_plan(args: Namespace) -> CommandResult:
    from .checks import make_plan
    from .gates.source import digest_bytes

    document, data = make_plan(args.repo, args.profile)
    _emit_file(args, args.output, data, replace=args.replace_output)
    digest = digest_bytes(data)
    status = DecisionStatus(document["preflight"]["status"])
    return CommandResult(f"Plan preflight {status}\nApproval digest: {digest}",
                         document | {"plan_sha256": digest}, _DECISION_EXITS[status])


def check_source(args: Namespace) -> CommandResult:
    from .checks import approve_plan, execute_plan
    from .paths import UnsafePathError, create_output_directory

    approved = approve_plan(args.repo, args.plan, args.plan_digest)
    try:
        create_output_directory(args.output, args.repo, allow_empty=args.replace_output)
    except FileExistsError as error:
        raise PkgFlightError(ErrorCode.POLICY_BLOCKED, "Check evidence requires a new or empty output directory.") from error
    except UnsafePathError as error:
        raise PkgFlightError(ErrorCode.AUTHORITY_MISSING, "Output crosses a protected path boundary.") from error
    except OSError as error:
        raise PkgFlightError(
            ErrorCode.EXECUTION_FAILED, "Cannot create the report directory. Use a physical, writable output path.",
        ) from error
    document = execute_plan(approved)
    _emit_file(args, args.output / "check.json", (reports.json_text(document) + "\n").encode("utf-8"), replace=False)
    status = DecisionStatus(document["decision"]["status"])
    return CommandResult(reports.check_text(document), document, _DECISION_EXITS[status])


def candidate(args: Namespace) -> CommandResult:
    from .adapters.builder import BuildError
    from .adapters.installer import InstallError
    from .evidence.candidate import create_candidate
    from .evidence.canonical import EvidenceError
    from .paths import UnsafePathError

    try:
        sealed = create_candidate(args.repo, args.plan, args.plan_digest, args.output, args.wheelhouse,
                                  repository=args.repository, interpreters=tuple(args.python))
    except (FileExistsError, UnsafePathError) as error:
        raise PkgFlightError(ErrorCode.POLICY_BLOCKED, "Candidate output requires a fresh safe directory.") from error
    except BuildError as error:
        raise PkgFlightError(ErrorCode.BUILD_FAILED, str(error)) from error
    except InstallError as error:
        raise PkgFlightError(ErrorCode.EXECUTION_FAILED, str(error)) from error
    except EvidenceError as error:
        raise PkgFlightError(ErrorCode.POLICY_BLOCKED, str(error)) from error
    except OSError as error:
        raise PkgFlightError(ErrorCode.EXECUTION_FAILED, "Candidate inputs or output could not be read safely.") from error
    return CommandResult(f"Sealed and verified {sealed.candidate_id}", sealed.to_dict())


def verify(args: Namespace) -> CommandResult:
    from .evidence.verifier import verify_candidate

    result = verify_candidate(args.candidate, expected_id=args.expected_id)
    return CommandResult(f"Verify {result.status} ({result.reason_code})", result.to_dict(),
                         _DECISION_EXITS[result.status])


def report(args: Namespace) -> CommandResult:
    from .lifecycle import report_candidate

    result = report_candidate(args.candidate, expected_id=args.expected_id)
    return CommandResult(f"Candidate {result.status} ({result.state})\nPublication {result.publication}",
                         result.to_dict(), _DECISION_EXITS[result.status])


def _static_inspection(args: Namespace, *, load_config: bool) -> CommandResult:
    from .inventory import inspect_project as observe_project
    from .paths import UnsafePathError, open_regular, validate_paths

    inventory = observe_project(args.repo)
    path_findings = [
        finding for finding in inventory.findings
        if finding.code is ErrorCode.SOURCE_UNRESOLVED and finding.path is not None
    ]
    try:
        validate_paths(set(inventory.tracked_paths + inventory.changed_paths + inventory.untracked_paths))
    except UnsafePathError as error:
        path_findings.append(FindingV1(ErrorCode.SOURCE_UNRESOLVED, str(error)))
    for path in inventory.untracked_paths:
        try:
            with open_regular(args.repo, path):
                pass
        except (OSError, UnsafePathError):
            path_findings.append(FindingV1(
                ErrorCode.SOURCE_UNRESOLVED, "Untracked path cannot be inspected safely.", path,
            ))

    policy = config_error = None
    if load_config:
        from .config import load_repository_policy

        try:
            policy = load_repository_policy(args.repo, args.config)
        except PkgFlightError as error:
            config_error = error
    document, exit_code = reports.static_document(
        args.command, inventory, policy, config_error, tuple(path_findings),
    )
    if policy is not None:
        from .checks import build_report, from_static

        checked = build_report(from_static(args.repo, inventory, policy))
        document["check_report"] = checked
        if exit_code == 0 and checked["decision"]["status"] == DecisionStatus.BLOCKED:
            document["status"] = "BLOCKED"
            exit_code = 2
    text = reports.static_text(document)
    if "check_report" in document:
        text += "\n" + reports.check_text(document["check_report"])
    output = getattr(args, "output", None)
    if output is not None:
        rendered = reports.json_text(document) if args.format == "json" else text
        _emit_file(args, output, (rendered + "\n").encode("utf-8"), replace=args.replace_output)
    return CommandResult(text, document, exit_code)


def template_command(args: Namespace) -> CommandResult:
    if find_spec("copier") is None:
        raise PkgFlightError(ErrorCode.DEPENDENCY_MISSING, "Install pkgflight[templates].")
    return unimplemented(args)
