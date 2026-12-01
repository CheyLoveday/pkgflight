"""Command-line interface for PkgFlight."""

import argparse
from importlib.util import find_spec
import sys

from . import __version__


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="pkgflight", description=__doc__)
    parser.add_argument("--version", action="store_true", help="show the installed version")
    commands = parser.add_subparsers(dest="command")
    init = commands.add_parser("init", help="preview a project template")
    init.add_argument("--template", required=True)
    init.add_argument("--destination", required=True)
    args = parser.parse_args(argv)

    if args.version:
        if __version__ is None:
            print("EXECUTION_FAILED: PkgFlight is not installed.", file=sys.stderr)
            return 4
        print(f"pkgflight {__version__}")
        return 0
    if args.command == "init":
        if find_spec("copier") is None:
            print("DEPENDENCY_MISSING: install pkgflight[templates].", file=sys.stderr)
            return 4
        print("NOT_IMPLEMENTED: init is not available yet.", file=sys.stderr)
        return 4
    parser.print_help()
    return 0
