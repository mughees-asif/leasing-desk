"""The `leasing-desk` command."""

import argparse
import json
import os
import re
import sys
from collections.abc import Mapping
from dataclasses import asdict
from datetime import date
from pathlib import Path

import anthropic
import duckdb
import uvicorn
from fastapi import FastAPI

from .app import create_app
from .claude import TIMEOUT_SECONDS, LiveClaude, SavedClaude
from .listings import ListingError, load_listings
from .rents.importer import ImportReport, SourceFormatError, import_rents
from .rents.report import build_report, to_markdown

DEMO = Path(__file__).parents[2] / "demo"


def main(argv: list[str]) -> int:
    """Run a command. Returns 0 for success, 1 for a failed data check, 2 for a bad input."""
    args = _parser().parse_args(argv)
    try:
        return args.command(args)
    except FileNotFoundError as error:
        print(f"File not found: {error.filename}", file=sys.stderr)
    except (SourceFormatError, ListingError) as error:
        print(error, file=sys.stderr)
    except (OSError, duckdb.Error) as error:
        print(str(error).splitlines()[0], file=sys.stderr)
    return 2


def run() -> None:
    sys.exit(main(sys.argv[1:]))


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="leasing-desk")
    areas = parser.add_subparsers(required=True)

    serve = areas.add_parser("serve", help="run the API on this computer, with made-up listings")
    serve.add_argument("--rents", type=Path, default=Path("data/rents.parquet"))
    serve.add_argument("--port", type=int, default=8000)
    serve.set_defaults(command=_serve)

    rents = areas.add_parser("rents", help="registered rent data")
    commands = rents.add_subparsers(required=True)

    load = commands.add_parser("import", help="clean a Rent Contracts download")
    load.add_argument("sources", nargs="+", type=Path, help="the CSV, or all of its parts")
    load.add_argument("--out", type=Path, required=True)
    load.add_argument("--since", type=date.fromisoformat, required=True, metavar="YYYY-MM-DD")
    load.set_defaults(command=_import)

    check = commands.add_parser("report", help="check whether an import is good enough to use")
    check.add_argument("--store", type=Path, required=True)
    check.add_argument("--out", type=Path, required=True)
    check.set_defaults(command=_report)
    return parser


def demo_app(rent_store: Path | None, env: Mapping[str, str]) -> FastAPI:
    """The API with the made-up brokerage. Without an API key, only its sample enquiries work."""
    samples = json.loads((DEMO / "enquiries.json").read_text(encoding="utf-8"))
    key = env.get("ANTHROPIC_API_KEY", "").strip()
    if key:
        claude = LiveClaude(
            anthropic.Anthropic(api_key=key, timeout=TIMEOUT_SECONDS, max_retries=1),
            read_model=env.get("READ_MODEL", "claude-haiku-5-5"),
            write_model=env.get("WRITE_MODEL", "claude-sonnet-5-5"),
        )
    else:
        claude = SavedClaude(samples)
    return create_app(
        claude=claude,
        listings=load_listings(DEMO / "listings.csv", DEMO / "mapping.toml"),
        rent_store=rent_store,
        samples=samples,
        mode="live" if key else "sample",
    )


def _serve(args: argparse.Namespace) -> int:
    app = demo_app(args.rents, os.environ)
    if not args.rents.exists():
        print(f"No rent data at {args.rents}, so rent checks are off. See the README.")
    if not os.environ.get("ANTHROPIC_API_KEY", "").strip():
        print("No ANTHROPIC_API_KEY, so only the sample enquiries work.")
    uvicorn.run(app, host="127.0.0.1", port=args.port, log_level="warning")
    return 0


def _import(args: argparse.Namespace) -> int:
    imported = import_rents(args.sources, args.out, since=args.since)
    _summary_path(args.out).write_text(json.dumps(asdict(imported), default=str, indent=2))
    files = f"{len(args.sources)} file{'s' if len(args.sources) > 1 else ''}"
    print(f"Kept {imported.rows_kept:,} of {imported.rows_read:,} rows from {files} in {args.out}")
    for reason, count in sorted(imported.dropped.items(), key=lambda item: -item[1]):
        print(f"  dropped {count:,}: {reason}")
    if warning := _missing_parts(args.sources):
        print(f"Warning: {warning}", file=sys.stderr)
    return 0


def _missing_parts(sources: list[Path]) -> str | None:
    """Spot gaps in numbered parts. A missing last part cannot be seen from the names alone."""
    matches = [re.search(r"_(\d{4})\.csv(\.gz)?$", source.name) for source in sources]
    numbers = {int(match[1]) for match in matches if match}
    if numbers == {1}:
        return "Only part 1 was given. Check the portal for more parts, then import them together."
    if missing := sorted(set(range(1, max(numbers, default=0))) - numbers):
        parts = f"part{'s' if len(missing) > 1 else ''} {', '.join(map(str, missing))}"
        return f"Missing {parts}. Counts will be too low until every part is imported together."
    return None


def _report(args: argparse.Namespace) -> int:
    saved = json.loads(_summary_path(args.store).read_text())
    for name in ("newest_start", "loaded_on"):
        saved[name] = saved[name] and date.fromisoformat(saved[name])
    imported = ImportReport(**saved)
    report = build_report(args.store, imported)
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(to_markdown(report, imported), encoding="utf-8")
    print(f"{'Pass' if report.passed else 'Fail'}. Details in {args.out}")
    return 0 if report.passed else 1


def _summary_path(store: Path) -> Path:
    return store.with_suffix(".import.json")
