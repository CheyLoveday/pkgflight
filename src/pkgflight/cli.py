"""Command-line interface for PkgFlight."""

from __future__ import annotations

import argparse
from contextlib import redirect_stdout
from enum import IntEnum
from io import StringIO
import json
from pathlib import Path
import re
import sys

from . import __version__, reports, services
from .types import ErrorCode, PkgFlightError, PolicyProfile


class ExitCode(IntEnum):
    SUCCESS = 0
    BLOCKED = 2
    INVALID = 3
    INCOMPLETE = 4
    INTEGRITY = 5
    FORBIDDEN = 6


_EXIT_CODES = {
    ErrorCode.ARGUMENT_INVALID: ExitCode.INVALID,
    ErrorCode.CONFIG_INVALID: ExitCode.INVALID,
    ErrorCode.SOURCE_UNRESOLVED: ExitCode.BLOCKED,
    ErrorCode.POLICY_BLOCKED: ExitCode.BLOCKED,
    ErrorCode.ARTIFACT_INVALID: ExitCode.INTEGRITY,
    ErrorCode.EVIDENCE_INVALID: ExitCode.INTEGRITY,
    ErrorCode.AUTHORITY_MISSING: ExitCode.FORBIDDEN,
}


class ArgumentParser(argparse.ArgumentParser):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, allow_abbrev=False, **kwargs)

    def error(self, message: str) -> None:
        raise PkgFlightError(ErrorCode.ARGUMENT_INVALID, message)


def _add_format(parser: argparse.ArgumentParser) -> None:
    parser.add_argument("--format", choices=("text", "json"), default="text")


def _add_output(parser: argparse.ArgumentParser, *, required: bool, directory: bool = False) -> None:
    parser.add_argument("--output", type=Path, required=required, metavar="DIR" if directory else "FILE")
    parser.add_argument("--replace-output", action="store_true", help="allow explicit output replacement")
    parser.set_defaults(output_directory=directory)


def _add_template_mode(parser: argparse.ArgumentParser) -> None:
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--dry-run", action="store_true", help="preview changes (default)")
    mode.add_argument("--apply", action="store_true", help="apply the reviewed diff")
    parser.add_argument("--plan-digest", help="SHA-256 digest of the reviewed plan")
    parser.set_defaults(template_mode=True)


def _parser() -> ArgumentParser:
    parser = ArgumentParser(prog="pkgflight", description="Qualify pure-Python packages.")
    parser.add_argument("--version", action="store_true", help="show the installed version")
    commands = parser.add_subparsers(dest="command", metavar="COMMAND")

    inspect = commands.add_parser("inspect", help="inventory a repository without executing it")
    inspect.add_argument("--repo", type=Path, required=True)
    _add_format(inspect)
    _add_output(inspect, required=False)
    inspect.set_defaults(service=services.inspect_project)

    doctor = commands.add_parser("doctor", help="check static project and policy readiness")
    doctor.add_argument("--repo", type=Path, required=True)
    doctor.add_argument("--config", type=Path)
    _add_format(doctor)
    doctor.set_defaults(service=services.doctor)

    plan = commands.add_parser("plan", help="write a reviewable gate plan")
    plan.add_argument("--repo", type=Path, required=True)
    plan.add_argument("--profile", choices=tuple(PolicyProfile))
    _add_format(plan)
    _add_output(plan, required=True)
    plan.set_defaults(service=services.check_plan)

    check = commands.add_parser("check", help="run the planned source checks")
    check.add_argument("--repo", type=Path, required=True)
    check.add_argument("--plan", type=Path, required=True)
    check.add_argument("--plan-digest", help="explicitly approve the reviewed plan bytes")
    _add_format(check)
    _add_output(check, required=True, directory=True)
    check.set_defaults(service=services.check_source)

    candidate = commands.add_parser("candidate", help="qualify and seal a distribution candidate")
    candidate.add_argument("--repo", type=Path, required=True)
    candidate.add_argument("--plan", type=Path, required=True)
    candidate.add_argument("--plan-digest", help="explicitly approve the reviewed plan bytes")
    candidate.add_argument("--wheelhouse", type=Path, required=True, help="trusted local directory of pinned wheels")
    candidate.add_argument("--python", type=Path, action="append", default=[],
                           help="trusted interpreter executable for one declared cell; repeat for each cell")
    candidate.add_argument("--repository", help="credential-free HTTPS repository locator (defaults to local Git origin)")
    candidate.add_argument("--output", type=Path, required=True, metavar="DIR")
    _add_format(candidate)
    candidate.set_defaults(service=services.candidate, replace_output=False, output_directory=True)

    for name, help_text in (
        ("verify", "verify sealed candidate evidence offline"),
        ("report", "render the candidate verification status"),
    ):
        command = commands.add_parser(name, help=help_text)
        command.add_argument("--candidate", type=Path, required=True)
        _add_format(command)
        if name == "verify":
            command.add_argument("--expected-id", help="compare with a separately trusted candidate ID")
            command.set_defaults(service=services.verify)
        else:
            command.set_defaults(service=services.unimplemented)

    init = commands.add_parser("init", help="preview or apply a new project template")
    init.add_argument("--template", required=True)
    init.add_argument("--destination", type=Path, required=True)
    _add_template_mode(init)
    init.set_defaults(service=services.template_command)

    for name, help_text in (
        ("adopt", "plan reviewed changes to an existing project"),
        ("sync", "plan an update to a pinned project template"),
    ):
        command = commands.add_parser(name, help=help_text)
        command.add_argument("--repo", type=Path, required=True)
        _add_output(command, required=True)
        _add_template_mode(command)
        command.set_defaults(service=services.template_command)
    return parser


def _wants_json(argv: list[str]) -> bool:
    selected = "text"
    for index, argument in enumerate(argv):
        if argument == "--":
            break
        if argument.startswith("--format="):
            selected = argument.split("=", 1)[1]
        elif argument == "--format" and index + 1 < len(argv):
            selected = argv[index + 1]
    return selected == "json"


def _validate_arguments(args: argparse.Namespace) -> None:
    if getattr(args, "template_mode", False):
        if args.apply and (args.plan_digest is None or not re.fullmatch(
            r"sha256:[0-9a-f]{64}", args.plan_digest
        )):
            raise PkgFlightError(ErrorCode.ARGUMENT_INVALID, "--apply requires --plan-digest sha256:<digest>")
        if not args.apply and args.plan_digest is not None:
            raise PkgFlightError(ErrorCode.ARGUMENT_INVALID, "--plan-digest requires --apply")
        args.dry_run = not args.apply
    if getattr(args, "replace_output", False) and getattr(args, "output", None) is None:
        raise PkgFlightError(ErrorCode.ARGUMENT_INVALID, "--replace-output requires --output")


def _write_error(error: PkgFlightError, json_output: bool) -> ExitCode:
    print(f"{error.code}: {error}", file=sys.stderr)
    exit_code = _EXIT_CODES.get(error.code, ExitCode.INCOMPLETE)
    if json_output:
        details = {
            "code": error.code.value, "message": str(error), "gate_id": error.gate_id,
            "candidate_id": error.candidate_id, "hint": error.hint,
        }
        print(json.dumps({
            "schema_version": "pkgflight-cli-error/v1",
            "exit_code": exit_code,
            "error": details,
        }, sort_keys=True))
    return exit_code


def main(argv: list[str] | None = None) -> int:
    argv = sys.argv[1:] if argv is None else argv
    parser = _parser()
    json_output = _wants_json(argv)
    try:
        args = parser.parse_args(argv)
        if args.version:
            if __version__ is None:
                raise PkgFlightError(ErrorCode.EXECUTION_FAILED, "PkgFlight is not installed.")
            print(f"pkgflight {__version__}")
            return ExitCode.SUCCESS
        if args.command is None:
            parser.print_help()
            return ExitCode.SUCCESS
        _validate_arguments(args)
        services.preflight_output(args)
        if json_output:
            with redirect_stdout(StringIO()) as stray_output:
                result = args.service(args)
            if stray_output.getvalue():
                raise PkgFlightError(ErrorCode.EXECUTION_FAILED, "Unexpected service stdout.")
            try:
                answer = reports.json_text(result.document)
            except (TypeError, ValueError) as error:
                raise PkgFlightError(ErrorCode.EXECUTION_FAILED, "Invalid service JSON.") from error
            print(answer)
        else:
            result = args.service(args)
            print(result.text)
        return result.exit_code
    except PkgFlightError as error:
        return _write_error(error, json_output)
