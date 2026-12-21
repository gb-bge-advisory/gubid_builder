"""Command-line entry point for the experimental structural helper."""

import argparse
import json
import sqlite3
import sys

from .database import PROFILES, SCHEMA_VERSION, initialize, migrate, outgoing_edges, validate
from .compiler import compile_c
from .example import create_example
from .interchange import export_json, import_json


def main(argv=None):
    parser = argparse.ArgumentParser(description="Experimental GUBID database helper")
    commands = parser.add_subparsers(dest="command", required=True)
    for name in ("init", "migrate", "validate", "edges", "export", "import", "example", "compile-c"):
        command = commands.add_parser(name)
        command.add_argument("path", help="Path to the SQLite code database")
        if name == "validate":
            command.add_argument("--profile", choices=PROFILES, default="draft")
        elif name == "edges":
            command.add_argument("source_id", type=int, help="Node ID (0 for roots)")
        elif name == "import":
            command.add_argument("json_path", help="Path to interchange JSON")
    args = parser.parse_args(argv)

    try:
        if args.command == "init":
            initialize(args.path)
            print(f"Created experimental database: {args.path}")
            return 0
        if args.command == "example":
            create_example(args.path)
            print(f"Created example database: {args.path}")
            return 0
        if args.command == "compile-c":
            print(compile_c(args.path), end="")
            return 0
        if args.command == "migrate":
            changed = migrate(args.path)
            print(f"Database {'migrated to' if changed else 'already at'} version {SCHEMA_VERSION}.")
            return 0
        if args.command == "edges":
            print(json.dumps(outgoing_edges(args.path, args.source_id), indent=2))
            return 0
        if args.command == "export":
            print(export_json(args.path), end="")
            return 0
        if args.command == "import":
            with open(args.json_path, encoding="utf-8") as source:
                import_json(args.path, source.read())
            print(f"Imported experimental database: {args.path}")
            return 0
        issues = validate(args.path, args.profile)
    except (OSError, sqlite3.Error, ValueError) as error:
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
