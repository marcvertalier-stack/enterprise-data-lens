"""Command-line interface for enterprise-data-lens."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from enterprise_data_lens.pipeline import inspect_file
from enterprise_data_lens.reporting.json_report import write_json_report
from enterprise_data_lens.reporting.summary import render_summary


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="enterprise-data-lens",
        description=(
            "Inspect business CSV/XLSX files and produce a deterministic "
            "quality diagnosis without modifying the data."
        ),
    )
    subparsers = parser.add_subparsers(dest="command", required=True)

    inspect_parser = subparsers.add_parser(
        "inspect",
        help="Inspect a CSV or XLSX file and emit a structured report.",
    )
    inspect_parser.add_argument("path", type=Path, help="Path to the file to inspect")
    inspect_parser.add_argument(
        "--config",
        type=Path,
        default=None,
        help="Optional YAML inspector configuration",
    )
    inspect_parser.add_argument(
        "--columns-config",
        type=Path,
        default=None,
        help="Optional YAML listing in-scope sheets and columns",
    )
    inspect_parser.add_argument(
        "--output",
        type=Path,
        default=None,
        help="Optional path for the JSON report",
    )
    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)

    if args.command == "inspect":
        report = inspect_file(
            args.path,
            config=args.config,
            columns_config=args.columns_config,
        )
        if args.output is not None:
            write_json_report(report, args.output)
        sys.stdout.write(render_summary(report))
        return 0

    parser.error(f"Unknown command: {args.command}")
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
