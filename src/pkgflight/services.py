"""Command services and filesystem preflight for explicit CLI output."""

from argparse import Namespace
from dataclasses import dataclass
from importlib.util import find_spec
import os
import stat

from . import reports
from .types import ErrorCode, FindingV1, PkgFlightError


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


def _static_inspection(args: Namespace, *, load_config: bool) -> CommandResult:
    from .inventory import inspect_project as observe_project
    from .paths import UnsafePathError, open_regular, validate_paths, write_output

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
    text = reports.static_text(document)
    output = getattr(args, "output", None)
    if output is not None:
        rendered = reports.json_text(document) if args.format == "json" else text
        try:
            write_output(output, args.repo, (rendered + "\n").encode("utf-8"), replace=args.replace_output)
        except FileExistsError as error:
            raise PkgFlightError(ErrorCode.POLICY_BLOCKED, "Output already exists.") from error
        except UnsafePathError as error:
            raise PkgFlightError(ErrorCode.AUTHORITY_MISSING, "Output crosses a protected path boundary.") from error
        except OSError as error:
            raise PkgFlightError(ErrorCode.EXECUTION_FAILED, "Cannot write the requested report.") from error
    return CommandResult(text, document, exit_code)


def template_command(args: Namespace) -> CommandResult:
    if find_spec("copier") is None:
        raise PkgFlightError(ErrorCode.DEPENDENCY_MISSING, "Install pkgflight[templates].")
    return unimplemented(args)
