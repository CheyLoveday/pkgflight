"""Command services and filesystem preflight for explicit CLI output."""

from argparse import Namespace
from dataclasses import dataclass
from importlib.util import find_spec
import os
import stat

from .types import ErrorCode, PkgFlightError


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
    return unimplemented(args)


def doctor(args: Namespace) -> CommandResult:
    return unimplemented(args)


def template_command(args: Namespace) -> CommandResult:
    if find_spec("copier") is None:
        raise PkgFlightError(ErrorCode.DEPENDENCY_MISSING, "Install pkgflight[templates].")
    return unimplemented(args)
