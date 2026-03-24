# Arena Pricing Tracker

This is a Python scraper for benchmarking fan-friendly pricing programs across top sports venues. It is built for a practical interview demo: pull official pages, normalize the pricing initiatives, and export clean datasets you can discuss with an executive audience.

## What It Tracks

- `pricing initiatives`: value menus, member discounts, beer specials, meal deals
- `item-level prices`: when the official source publishes a structured menu
- `official source URLs`: every record points back to the venue or team page

The starter sources currently include:

- TD Garden
- Mercedes-Benz Stadium
- Climate Pledge Arena
- T-Mobile Arena
- Ball Arena
- Amerant Bank Arena

## Quick Start

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -e ".[dev]"
python -m arena_pricing_tracker.cli scrape
```

That writes:

- `output/pricing_initiatives.csv`
- `output/pricing_initiatives.json`
- `output/menu_items.csv`
- `output/menu_items.json`

Generate a browser-ready executive briefing:

```bash
python -m arena_pricing_tracker.cli report
```

Refresh the scrape and rebuild the report in one step:

```bash
python -m arena_pricing_tracker.cli report --refresh
```

## Example Use

Scrape every configured source:

```bash
python -m arena_pricing_tracker.cli scrape
```

Scrape only Bruins-relevant peer benchmarks:

```bash
python -m arena_pricing_tracker.cli scrape --source td_garden --source mercedes_benz --source climate_pledge
```

List the configured sources:

```bash
python -m arena_pricing_tracker.cli list-sources
```

Create the HTML report:

```bash
python -m arena_pricing_tracker.cli report
```

## Output Shape

`pricing_initiatives.csv` includes fields such as:

- `team`
- `venue`
- `initiative_type`
- `initiative_name`
- `audience`
- `price_text`
- `price_value`
- `items_included`
- `location_scope`
- `description`
- `source_url`

`menu_items.csv` includes fields such as:

- `team`
- `venue`
- `program_name`
- `item_name`
- `price_value`
- `description`
- `source_url`

Generated presentation file:

- `output/executive_briefing.html`

## Interview Angle

This scraper helps tell a sharp story:

1. Compare TD Garden against peer venues on visible fan-value offers.
2. Separate broad discount strategies from specific staple-item pricing.
3. Turn qualitative fan-experience ideas into a repeatable data product.

Strong follow-on ideas:

- add a Streamlit or Flask dashboard
- compute a `Family Basket Index`
- score `value coverage` by venue
- add season-over-season change tracking
- merge in attendance and concession-per-cap data

## Notes

- This project intentionally targets public, official pages first.
- Some arena websites are highly customized, so the scraper uses a mix of source-specific parsers and lighter text-pattern extraction.
- Item-level detail is only exported when the source exposes it clearly.
- The HTML briefing is designed for non-technical stakeholders and can be opened directly in any browser or printed to PDF.
