"""Command-line entry point for the experimental structural helper."""

import argparse
import sqlite3
import sys

from .database import initialize, validate


def main(argv=None):
    parser = argparse.ArgumentParser(description="Experimental GUBID database helper")
    commands = parser.add_subparsers(dest="command", required=True)
    for name in ("init", "validate"):
        command = commands.add_parser(name)
        command.add_argument("path", help="Path to the SQLite code database")
    args = parser.parse_args(argv)

    try:
        if args.command == "init":
            initialize(args.path)
            print(f"Created experimental database: {args.path}")
            return 0
        issues = validate(args.path)
    except (OSError, sqlite3.Error) as error:
        print(f"Error: {error}", file=sys.stderr)
        return 2
    if issues:
        for issue in issues:
            print(issue, file=sys.stderr)
        return 1
    print("Structural checks passed; this is not semantic validation.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
