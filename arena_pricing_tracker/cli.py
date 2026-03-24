from __future__ import annotations

import argparse
import sys
from pathlib import Path
from typing import List

from .report import generate_report
from .scraper import persist_results
from .scraper import scrape_sources
from .scraper import summarize_counts
from .sources import DEFAULT_SOURCES
from .sources import get_sources_by_id


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Scrape official arena pricing initiatives.")
    subparsers = parser.add_subparsers(dest="command")

    list_parser = subparsers.add_parser("list-sources", help="List configured source IDs")
    list_parser.set_defaults(command="list-sources")

    scrape_parser = subparsers.add_parser("scrape", help="Run the arena pricing scraper")
    scrape_parser.add_argument(
        "--source",
        dest="sources",
        action="append",
        choices=[source.source_id for source in DEFAULT_SOURCES],
        help="Scrape only one or more specific sources",
    )
    scrape_parser.add_argument(
        "--output-dir",
        default="output",
        help="Directory where CSV and JSON files will be written",
    )
    scrape_parser.set_defaults(command="scrape")

    report_parser = subparsers.add_parser("report", help="Generate an executive HTML briefing")
    report_parser.add_argument(
        "--output-dir",
        default="output",
        help="Directory where CSV/JSON outputs already exist and the HTML report will be written",
    )
    report_parser.add_argument(
        "--refresh",
        action="store_true",
        help="Refresh the scrape before building the report",
    )
    report_parser.set_defaults(command="report")

    return parser


def list_sources() -> int:
    for source in DEFAULT_SOURCES:
        print("{0}: {1} ({2})".format(source.source_id, source.venue, source.team))
    return 0


def run_scrape(selected_ids: List[str], output_dir: str) -> int:
    selected_sources = get_sources_by_id(selected_ids) if selected_ids else DEFAULT_SOURCES
    result, errors = scrape_sources(selected_sources)
    persist_results(result, Path(output_dir))

    print("Scrape complete: {0}".format(summarize_counts(result)))
    print("Wrote results to {0}".format(Path(output_dir).resolve()))

    if errors:
        for source_id, error_message in sorted(errors.items()):
            print("Source failed: {0} -> {1}".format(source_id, error_message), file=sys.stderr)
        return 1
    return 0


def run_report(output_dir: str, refresh: bool) -> int:
    if refresh:
        scrape_exit_code = run_scrape([], output_dir)
        if scrape_exit_code != 0:
            return scrape_exit_code

    report_path = generate_report(Path(output_dir))
    print("Report written to {0}".format(report_path.resolve()))
    return 0


def main() -> int:
    parser = build_parser()
    args = parser.parse_args()

    if args.command == "list-sources":
        return list_sources()

    if args.command == "scrape":
        return run_scrape(args.sources or [], args.output_dir)

    if args.command == "report":
        return run_report(args.output_dir, args.refresh)

    parser.print_help()
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
