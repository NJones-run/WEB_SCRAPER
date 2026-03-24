from __future__ import annotations

import csv
import json
from pathlib import Path
from typing import Dict
from typing import Iterable
from typing import List
from typing import Tuple

import requests

from .extractors import EXTRACTOR_MAP
from .models import MenuItem
from .models import PricingInitiative
from .models import SourceResult
from .models import VenueSource


USER_AGENT = "ArenaPricingTracker/0.1 (+https://github.com/NJones-run/WEB_SCRAPER)"
INITIATIVE_FIELDS = [
    "source_id",
    "team",
    "venue",
    "league",
    "initiative_type",
    "initiative_name",
    "audience",
    "price_text",
    "price_value",
    "items_included",
    "location_scope",
    "description",
    "source_url",
    "notes",
]
MENU_ITEM_FIELDS = [
    "source_id",
    "team",
    "venue",
    "league",
    "program_name",
    "item_name",
    "price_text",
    "price_value",
    "description",
    "source_url",
]


def fetch_html(url: str, timeout: int = 30) -> str:
    response = requests.get(
        url,
        timeout=timeout,
        headers={
            "User-Agent": USER_AGENT,
            "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
        },
    )
    response.raise_for_status()
    response.encoding = response.encoding or response.apparent_encoding
    return response.text


def scrape_source(source: VenueSource) -> SourceResult:
    html_text = fetch_html(source.url)
    extractor = EXTRACTOR_MAP[source.extractor]
    return extractor(html_text, source)


def scrape_sources(sources: Iterable[VenueSource]) -> Tuple[SourceResult, Dict[str, str]]:
    combined = SourceResult()
    errors = {}  # type: Dict[str, str]

    for source in sources:
        try:
            result = scrape_source(source)
        except Exception as exc:  # pragma: no cover - surfaced in CLI output
            errors[source.source_id] = str(exc)
            continue
        combined.extend(result)

    return combined, errors


def ensure_output_dir(output_dir: Path) -> None:
    output_dir.mkdir(parents=True, exist_ok=True)


def write_csv(path: Path, rows: List[Dict[str, object]], fieldnames: List[str]) -> None:
    with path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(rows)


def write_json(path: Path, rows: List[Dict[str, object]]) -> None:
    with path.open("w", encoding="utf-8") as handle:
        json.dump(rows, handle, indent=2)


def persist_results(result: SourceResult, output_dir: Path) -> None:
    ensure_output_dir(output_dir)

    initiative_rows = [initiative.to_dict() for initiative in result.initiatives]
    menu_item_rows = [item.to_dict() for item in result.menu_items]

    write_csv(output_dir / "pricing_initiatives.csv", initiative_rows, INITIATIVE_FIELDS)
    write_json(output_dir / "pricing_initiatives.json", initiative_rows)
    write_csv(output_dir / "menu_items.csv", menu_item_rows, MENU_ITEM_FIELDS)
    write_json(output_dir / "menu_items.json", menu_item_rows)


def summarize_counts(result: SourceResult) -> str:
    return "{0} initiatives, {1} menu items".format(
        len(result.initiatives),
        len(result.menu_items),
    )
