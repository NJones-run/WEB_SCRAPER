from __future__ import annotations

import csv
import html
import re
from collections import defaultdict
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import Dict
from typing import List
from typing import Optional
from typing import Sequence
from typing import Tuple


REQUIRED_BASKET_CATEGORIES = ("hot_dog", "pretzel", "popcorn", "soda")
CATEGORY_LABELS = {
    "hot_dog": "Hot Dog",
    "pretzel": "Pretzel",
    "popcorn": "Popcorn",
    "soda": "Soda",
    "water": "Water",
    "beer": "Beer",
}


@dataclass
class BasketResult:
    venue: str
    team: str
    total_price: float
    category_prices: Dict[str, float]


def load_csv_rows(path: Path) -> List[Dict[str, str]]:
    with path.open("r", encoding="utf-8", newline="") as handle:
        return list(csv.DictReader(handle))


def parse_float(value: str) -> Optional[float]:
    if value is None or value == "":
        return None
    try:
        return float(value)
    except ValueError:
        return None


def money(value: Optional[float]) -> str:
    if value is None:
        return "Not published"
    return "${0:,.2f}".format(value)


def format_timestamp() -> str:
    return datetime.now().strftime("%B %d, %Y at %I:%M %p")


def normalize_copy(value: str) -> str:
    value = " ".join((value or "").split()).replace(", and ", " and ")
    return re.sub(r"\s+([,.;:])", r"\1", value).strip()


def strip_price_prefix(title: str, price_text: str) -> str:
    cleaned_title = normalize_copy(title)
    prefix = normalize_copy(price_text)
    if prefix and cleaned_title.startswith(prefix):
        cleaned_title = cleaned_title[len(prefix):].strip(" -")
    return cleaned_title or normalize_copy(title)


def format_price_signal(row: Dict[str, str]) -> str:
    price_text = row.get("price_text", "")
    initiative_type = row.get("initiative_type", "")
    lookup = {
        "value_menu": "{0} menu",
        "beer_special": "{0} beer",
        "member_discount": "{0} member discount",
        "bundle": "{0} bundle",
    }
    template = lookup.get(initiative_type, "{0}")
    return template.format(price_text)


def classify_item(item_name: str) -> Optional[str]:
    lowered = item_name.lower()
    if "hot dog" in lowered or lowered.endswith("dogs") or "hotdog" in lowered:
        return "hot_dog"
    if "pretzel" in lowered:
        return "pretzel"
    if "popcorn" in lowered:
        return "popcorn"
    if "soda" in lowered:
        return "soda"
    if "water" in lowered:
        return "water"
    if any(token in lowered for token in ("beer", "ipa", "ale", "lager", "draft", "cider", "coors", "michelob", "yuengling", "corona")):
        return "beer"
    return None


def group_by_venue(rows: Sequence[Dict[str, str]]) -> Dict[str, List[Dict[str, str]]]:
    grouped: Dict[str, List[Dict[str, str]]] = defaultdict(list)
    for row in rows:
        grouped[row["venue"]].append(row)
    return grouped


def compute_basket_results(menu_rows: Sequence[Dict[str, str]]) -> List[BasketResult]:
    venue_category_prices: Dict[Tuple[str, str], Dict[str, float]] = defaultdict(dict)

    for row in menu_rows:
        price_value = parse_float(row.get("price_value", ""))
        if price_value is None:
            continue
        category = classify_item(row.get("item_name", ""))
        if not category:
            continue
        key = (row["venue"], row["team"])
        existing = venue_category_prices[key].get(category)
        if existing is None or price_value < existing:
            venue_category_prices[key][category] = price_value

    basket_results = []
    for (venue, team), category_prices in venue_category_prices.items():
        if not all(category in category_prices for category in REQUIRED_BASKET_CATEGORIES):
            continue
        total = sum(category_prices[category] for category in REQUIRED_BASKET_CATEGORIES)
        basket_results.append(
            BasketResult(
                venue=venue,
                team=team,
                total_price=total,
                category_prices=category_prices,
            )
        )

    return sorted(basket_results, key=lambda item: item.total_price)


def initiative_badge_label(initiative_type: str) -> str:
    lookup = {
        "value_menu": "Value Menu",
        "member_discount": "Member Discount",
        "beer_special": "Beer Special",
        "bundle": "Bundle Deal",
    }
    return lookup.get(initiative_type, initiative_type.replace("_", " ").title())


def summarize_venue_initiatives(initiative_rows: Sequence[Dict[str, str]]) -> str:
    labels = [initiative_badge_label(row["initiative_type"]) for row in initiative_rows]
    seen = []
    for label in labels:
        if label not in seen:
            seen.append(label)
    return ", ".join(seen)


def get_td_garden_snapshot(initiative_rows: Sequence[Dict[str, str]]) -> List[Dict[str, str]]:
    return [row for row in initiative_rows if row.get("source_id") == "td_garden"]


def compute_summary_metrics(
    initiative_rows: Sequence[Dict[str, str]],
    menu_rows: Sequence[Dict[str, str]],
) -> Dict[str, object]:
    venues = sorted({row["venue"] for row in initiative_rows})
    value_menu_venues = sorted({row["venue"] for row in initiative_rows if row["initiative_type"] == "value_menu"})
    member_discount_venues = sorted({row["venue"] for row in initiative_rows if row["initiative_type"] == "member_discount"})
    basket_results = compute_basket_results(menu_rows)
    cheapest_basket = basket_results[0] if basket_results else None

    return {
        "venue_count": len(venues),
        "value_menu_count": len(value_menu_venues),
        "member_discount_count": len(member_discount_venues),
        "full_basket_count": len(basket_results),
        "cheapest_basket": cheapest_basket,
        "td_garden_snapshot": get_td_garden_snapshot(initiative_rows),
        "basket_results": basket_results,
    }


def build_key_takeaways(
    initiative_rows: Sequence[Dict[str, str]],
    menu_rows: Sequence[Dict[str, str]],
    metrics: Dict[str, object],
) -> List[str]:
    takeaways = []

    td_garden = metrics["td_garden_snapshot"]
    if td_garden:
        initiative_types = {row["initiative_type"]: row for row in td_garden}
        if "value_menu" in initiative_types and "beer_special" in initiative_types:
            takeaways.append(
                "We already have two visible fan-value levers in market: a $5 value menu and a $5 rotating beer offer."
            )
        else:
            takeaways.append(
                "We already have a visible fan-value offer in market at TD Garden, which gives us a base to refine rather than build from zero."
            )

    cheapest_basket = metrics["cheapest_basket"]
    if cheapest_basket:
        takeaways.append(
            "Among peers that publish all four staple items, {0} is currently lowest at {1} for Hot Dog + Pretzel + Popcorn + Soda.".format(
                cheapest_basket.venue,
                money(cheapest_basket.total_price),
            )
        )

    grouped = group_by_venue(initiative_rows)
    venues_with_multiple_strategies = [
        venue for venue, rows in grouped.items() if len({row["initiative_type"] for row in rows}) >= 2
    ]
    if venues_with_multiple_strategies:
        takeaways.append(
            "{0} peer venues combine more than one pricing tactic, which suggests the strongest fan-value programs are layered rather than one-off.".format(
                len(venues_with_multiple_strategies)
            )
        )

    if not takeaways:
        takeaways.append("Peer venues are using visible, easy-to-explain pricing offers rather than complex promotions.")

    return takeaways[:3]


def build_recommendations(metrics: Dict[str, object]) -> List[str]:
    recommendations = [
        "Keep our value story simple enough that a fan can understand it in one sentence before they enter the building.",
        "Publish menu items and locations in one place so fans do not have to rely on the chatbot or app to find the offer.",
        "Use peer basket pricing as a simple executive benchmark while we decide whether we want to optimize for perception, affordability, or season-ticket value.",
    ]

    if metrics["cheapest_basket"] is not None:
        recommendations[2] = (
            "Use the peer basket range as an executive benchmark: the lowest published four-item staple basket in this sample is "
            "{0}.".format(money(metrics["cheapest_basket"].total_price))
        )

    return recommendations


def build_peer_rows(
    initiative_rows: Sequence[Dict[str, str]],
    menu_rows: Sequence[Dict[str, str]],
) -> List[Dict[str, object]]:
    initiatives_by_venue = group_by_venue(initiative_rows)
    basket_lookup = {basket.venue: basket for basket in compute_basket_results(menu_rows)}
    rows = []

    for venue, venue_initiatives in sorted(initiatives_by_venue.items()):
        team = venue_initiatives[0]["team"]
        strategy_summary = summarize_venue_initiatives(venue_initiatives)
        headline = venue_initiatives[0]["initiative_name"]
        price_summary = " | ".join(
            filter(None, [format_price_signal(row) for row in venue_initiatives])
        )
        basket = basket_lookup.get(venue)
        rows.append(
            {
                "venue": venue,
                "team": team,
                "strategy_summary": strategy_summary,
                "headline": headline,
                "price_summary": price_summary,
                "basket_total": basket.total_price if basket else None,
                "source_url": venue_initiatives[0]["source_url"],
            }
        )

    return rows


def render_summary_card(label: str, value: str, note: str) -> str:
    return """
    <div class="metric-card">
      <div class="metric-label">{label}</div>
      <div class="metric-value">{value}</div>
      <div class="metric-note">{note}</div>
    </div>
    """.format(
        label=html.escape(label),
        value=html.escape(value),
        note=html.escape(note),
    )


def render_takeaway_list(items: Sequence[str]) -> str:
    joined = "\n".join(
        '<li>{0}</li>'.format(html.escape(item))
        for item in items
    )
    return "<ul class=\"takeaway-list\">{0}</ul>".format(joined)


def build_td_garden_card_content(row: Dict[str, str]) -> Tuple[str, str, str]:
    initiative_type = row.get("initiative_type", "")
    title = strip_price_prefix(row.get("initiative_name", ""), row.get("price_text", ""))
    location_scope = normalize_copy(row.get("location_scope", ""))

    if initiative_type == "value_menu":
        summary = "We currently offer select low-price food and beverage items through our value menu."
        detail = "Current locations: {0}.".format(location_scope) if location_scope else ""
        description = "{0} {1}".format(summary, detail).strip()
        return title or "Value Menu", row.get("price_text", ""), description

    if initiative_type == "beer_special":
        summary = "We currently promote a rotating $5 beer offer, with location communicated through the TD Garden Hub app."
        detail = "Current execution: location varies by event."
        return title or "Value Beer", row.get("price_text", ""), "{0} {1}".format(summary, detail)

    summary = normalize_copy(row.get("description", ""))
    return title or row.get("initiative_name", ""), row.get("price_text", ""), summary


def render_td_garden_cards(rows: Sequence[Dict[str, str]]) -> str:
    cards = []
    for row in rows:
        card_title, price_text, description = build_td_garden_card_content(row)
        cards.append(
            """
            <div class="initiative-card bruins-card">
              <div class="initiative-type">{initiative_type}</div>
              <h3>{initiative_name}</h3>
              <div class="initiative-price">{price_text}</div>
              <p>{description}</p>
            </div>
            """.format(
                initiative_type=html.escape(initiative_badge_label(row["initiative_type"])),
                initiative_name=html.escape(card_title),
                price_text=html.escape(price_text),
                description=html.escape(description),
            )
        )
    return "\n".join(cards)


def render_pilot_section() -> str:
    pilot_cards = [
        (
            "Pilot Goal",
            "Improve fan price perception and make our current value position easier to understand before fans enter the building.",
        ),
        (
            "Recommended Test",
            "Run a 4-6 game Bruins pilot built around one clearly branded staple-item offer using the same basket from this benchmark: 1 Hot Dog, 1 Pretzel, 1 Popcorn, and 1 Soda.",
        ),
        (
            "Execution",
            "Publish participating items and locations in one place, support with concourse signage, and pair the pilot with our existing $5 beer/value messaging rather than launching a separate complex promotion.",
        ),
        (
            "Success Measures",
            "Track awareness, attach rate, second-trip behavior, concession per cap, line speed, and post-game fan feedback to decide whether to scale, refine, or stop the program.",
        ),
    ]

    cards_html = "\n".join(
        """
        <div class="pilot-card">
          <div class="pilot-label">{label}</div>
          <p>{copy}</p>
        </div>
        """.format(label=html.escape(label), copy=html.escape(copy))
        for label, copy in pilot_cards
    )

    return """
    <section class="section" id="pilot">
      <h2>Recommended Pilot</h2>
      <p class="section-intro">
        The cleanest next step is not a full pricing overhaul. It is a short Bruins pilot that makes our value story simpler,
        more visible, and easier to measure against peer behavior.
      </p>
      <div class="pilot-grid">
        {cards_html}
      </div>
    </section>
    """.format(cards_html=cards_html)


def render_basket_recipe() -> str:
    items = ["1 Hot Dog", "1 Pretzel", "1 Popcorn", "1 Soda"]
    chips = "\n".join(
        '<div class="basket-chip">{0}</div>'.format(html.escape(item))
        for item in items
    )
    return """
    <div class="basket-recipe">
      <div class="basket-recipe-label">Core Basket Includes</div>
      <div class="basket-chip-row">
        {chips}
      </div>
      <div class="basket-recipe-note">
        For each venue, we take the lowest published price for each of these four staple items and add them together.
      </div>
    </div>
    """.format(chips=chips)


def render_basket_section(baskets: Sequence[BasketResult]) -> str:
    if not baskets:
        return """
        <div class="empty-state">
          No venue published enough staple-item detail to build a full basket comparison.
        </div>
        """

    max_total = max(item.total_price for item in baskets)
    blocks = []
    for basket in baskets:
        width = 0 if max_total == 0 else int((basket.total_price / max_total) * 100)
        detail = " | ".join(
            "{0}: {1}".format(CATEGORY_LABELS[key], money(basket.category_prices[key]))
            for key in REQUIRED_BASKET_CATEGORIES
        )
        blocks.append(
            """
            <div class="basket-row">
              <div class="basket-meta">
                <div class="basket-venue">{venue}</div>
                <div class="basket-team">{team}</div>
              </div>
              <div class="basket-bar-area">
                <div class="basket-bar" style="width: {width}%"></div>
              </div>
              <div class="basket-price">{total}</div>
              <div class="basket-detail">{detail}</div>
            </div>
            """.format(
                venue=html.escape(basket.venue),
                team=html.escape(basket.team),
                width=max(width, 12),
                total=html.escape(money(basket.total_price)),
                detail=html.escape(detail),
            )
        )
    return "\n".join(blocks)


def render_peer_table(rows: Sequence[Dict[str, object]]) -> str:
    body_rows = []
    for row in rows:
        body_rows.append(
            """
            <tr>
              <td>
                <div class="table-venue">{venue}</div>
                <div class="table-team">{team}</div>
              </td>
              <td>{strategy_summary}</td>
              <td>{headline}</td>
              <td>{price_summary}</td>
              <td>{basket_total}</td>
              <td><a href="{source_url}" target="_blank" rel="noreferrer">Source</a></td>
            </tr>
            """.format(
                venue=html.escape(str(row["venue"])),
                team=html.escape(str(row["team"])),
                strategy_summary=html.escape(str(row["strategy_summary"])),
                headline=html.escape(str(row["headline"])),
                price_summary=html.escape(str(row["price_summary"])),
                basket_total=html.escape(money(row["basket_total"] if isinstance(row["basket_total"], float) else None)),
                source_url=html.escape(str(row["source_url"])),
            )
        )
    return "\n".join(body_rows)


def render_sources(initiative_rows: Sequence[Dict[str, str]]) -> str:
    seen = set()
    links = []
    for row in initiative_rows:
        key = (row["venue"], row["source_url"])
        if key in seen:
            continue
        seen.add(key)
        links.append(
            '<li><a href="{url}" target="_blank" rel="noreferrer">{venue}</a></li>'.format(
                url=html.escape(row["source_url"]),
                venue=html.escape(row["venue"]),
            )
        )
    return "<ul class=\"source-list\">{0}</ul>".format("\n".join(links))


def build_report_html(
    initiative_rows: Sequence[Dict[str, str]],
    menu_rows: Sequence[Dict[str, str]],
    generated_at: str,
) -> str:
    metrics = compute_summary_metrics(initiative_rows, menu_rows)
    key_takeaways = build_key_takeaways(initiative_rows, menu_rows, metrics)
    recommendations = build_recommendations(metrics)
    td_garden_rows = metrics["td_garden_snapshot"]
    peer_rows = build_peer_rows(initiative_rows, menu_rows)
    baskets = metrics["basket_results"]

    cheapest_basket = metrics["cheapest_basket"]
    cheapest_note = (
        "{0} leads the published basket sample for Hot Dog + Pretzel + Popcorn + Soda.".format(cheapest_basket.venue)
        if cheapest_basket
        else "Not enough detail published for a basket benchmark."
    )

    summary_cards = "\n".join(
        [
            render_summary_card("Peer Venues Benchmarked", str(metrics["venue_count"]), "Public peer sources"),
            render_summary_card("Peer Value Menus", str(metrics["value_menu_count"]), "Visible low-price offers"),
            render_summary_card("Peer Member Discounts", str(metrics["member_discount_count"]), "Season ticket style perks"),
            render_summary_card(
                "Lowest Published Peer Basket",
                money(cheapest_basket.total_price) if cheapest_basket else "N/A",
                cheapest_note,
            ),
        ]
    )

    return """
<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="utf-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1" />
  <title>Bruins Fan-Value Executive Briefing</title>
  <style>
    :root {{
      --bg: #f7f1e3;
      --panel: #fffaf0;
      --ink: #171411;
      --muted: #6b6257;
      --gold: #d0a033;
      --gold-deep: #a97a1b;
      --line: #dfd3bb;
      --shadow: 0 18px 40px rgba(23, 20, 17, 0.08);
    }}
    * {{ box-sizing: border-box; }}
    body {{
      margin: 0;
      font-family: Georgia, "Times New Roman", serif;
      color: var(--ink);
      background:
        radial-gradient(circle at top left, rgba(208, 160, 51, 0.18), transparent 28%),
        linear-gradient(180deg, #f9f3e7 0%, #f2eadb 100%);
    }}
    a {{ color: #3b2a0f; }}
    .page {{
      width: min(1180px, calc(100% - 32px));
      margin: 24px auto 48px;
    }}
    .hero {{
      background: linear-gradient(135deg, rgba(23, 20, 17, 0.96), rgba(67, 50, 20, 0.94));
      color: white;
      border-radius: 28px;
      padding: 36px;
      box-shadow: var(--shadow);
      position: relative;
      overflow: hidden;
    }}
    .hero::after {{
      content: "";
      position: absolute;
      inset: auto -8% -30% auto;
      width: 260px;
      height: 260px;
      border-radius: 50%;
      background: rgba(208, 160, 51, 0.16);
      filter: blur(8px);
    }}
    .eyebrow {{
      letter-spacing: 0.2em;
      text-transform: uppercase;
      color: #f0d78f;
      font-size: 12px;
      margin-bottom: 14px;
    }}
    h1 {{
      margin: 0 0 10px;
      font-size: clamp(34px, 6vw, 58px);
      line-height: 1.02;
      max-width: 760px;
    }}
    .hero-subtitle {{
      font-size: 18px;
      max-width: 760px;
      line-height: 1.5;
      color: rgba(255, 248, 232, 0.88);
      margin-bottom: 18px;
    }}
    .timestamp {{
      color: rgba(255, 248, 232, 0.72);
      font-size: 14px;
    }}
    .section {{
      margin-top: 22px;
      background: rgba(255, 250, 240, 0.92);
      border: 1px solid var(--line);
      border-radius: 24px;
      padding: 28px;
      box-shadow: var(--shadow);
    }}
    .section h2 {{
      margin: 0 0 12px;
      font-size: 28px;
    }}
    .section-intro {{
      margin: 0 0 20px;
      color: var(--muted);
      line-height: 1.55;
      font-size: 16px;
    }}
    .metrics-grid {{
      display: grid;
      grid-template-columns: repeat(4, minmax(0, 1fr));
      gap: 16px;
    }}
    .metric-card {{
      background: white;
      border: 1px solid var(--line);
      border-radius: 22px;
      padding: 18px;
    }}
    .metric-label {{
      color: var(--muted);
      text-transform: uppercase;
      letter-spacing: 0.12em;
      font-size: 12px;
      margin-bottom: 10px;
    }}
    .metric-value {{
      font-size: 34px;
      font-weight: 700;
      margin-bottom: 8px;
    }}
    .metric-note {{
      font-size: 14px;
      color: var(--muted);
      line-height: 1.45;
    }}
    .two-col {{
      display: grid;
      grid-template-columns: 1.05fr 0.95fr;
      gap: 20px;
    }}
    .callout {{
      background: linear-gradient(180deg, rgba(208, 160, 51, 0.13), rgba(255, 255, 255, 0.7));
      border: 1px solid rgba(169, 122, 27, 0.18);
      border-radius: 22px;
      padding: 22px;
    }}
    .callout h3 {{
      margin: 0 0 10px;
      font-size: 22px;
    }}
    .takeaway-list {{
      margin: 0;
      padding-left: 18px;
      line-height: 1.7;
    }}
    .initiative-grid {{
      display: grid;
      grid-template-columns: repeat(2, minmax(0, 1fr));
      gap: 16px;
    }}
    .pilot-grid {{
      display: grid;
      grid-template-columns: repeat(2, minmax(0, 1fr));
      gap: 16px;
    }}
    .initiative-card {{
      background: white;
      border: 1px solid var(--line);
      border-radius: 22px;
      padding: 20px;
    }}
    .pilot-card {{
      background: white;
      border: 1px solid var(--line);
      border-radius: 22px;
      padding: 20px;
      border-top: 5px solid #4c3611;
    }}
    .bruins-card {{
      border-top: 5px solid var(--gold);
    }}
    .initiative-type {{
      font-size: 12px;
      text-transform: uppercase;
      letter-spacing: 0.14em;
      color: var(--gold-deep);
      margin-bottom: 10px;
    }}
    .initiative-card h3 {{
      margin: 0 0 10px;
      font-size: 26px;
    }}
    .initiative-price {{
      font-size: 24px;
      font-weight: 700;
      margin-bottom: 10px;
    }}
    .initiative-card p {{
      margin: 0 0 12px;
      color: var(--muted);
      line-height: 1.5;
    }}
    .initiative-location {{
      font-size: 14px;
      color: #4b4132;
    }}
    .pilot-label {{
      font-size: 12px;
      text-transform: uppercase;
      letter-spacing: 0.14em;
      color: #4c3611;
      margin-bottom: 10px;
    }}
    .pilot-card p {{
      margin: 0;
      color: var(--muted);
      line-height: 1.55;
    }}
    .table-wrap {{
      overflow-x: auto;
    }}
    table {{
      width: 100%;
      border-collapse: collapse;
      min-width: 860px;
      background: white;
      border-radius: 20px;
      overflow: hidden;
    }}
    th, td {{
      padding: 16px;
      border-bottom: 1px solid var(--line);
      text-align: left;
      vertical-align: top;
    }}
    th {{
      text-transform: uppercase;
      letter-spacing: 0.12em;
      font-size: 12px;
      color: var(--muted);
      background: #fbf6eb;
    }}
    .table-venue {{
      font-weight: 700;
      margin-bottom: 4px;
    }}
    .table-team {{
      color: var(--muted);
      font-size: 14px;
    }}
    .basket-row {{
      display: grid;
      grid-template-columns: 220px minmax(160px, 1fr) 120px;
      gap: 14px;
      align-items: center;
      margin-bottom: 16px;
    }}
    .basket-recipe {{
      background: white;
      border: 1px solid var(--line);
      border-radius: 20px;
      padding: 18px;
      margin-bottom: 18px;
    }}
    .basket-recipe-label {{
      text-transform: uppercase;
      letter-spacing: 0.12em;
      font-size: 12px;
      color: var(--muted);
      margin-bottom: 12px;
    }}
    .basket-chip-row {{
      display: flex;
      flex-wrap: wrap;
      gap: 10px;
      margin-bottom: 12px;
    }}
    .basket-chip {{
      padding: 10px 14px;
      border-radius: 999px;
      background: #f5ead2;
      border: 1px solid #e2c98f;
      font-weight: 700;
      color: #4c3611;
    }}
    .basket-recipe-note {{
      color: var(--muted);
      line-height: 1.5;
      font-size: 14px;
    }}
    .basket-meta {{
      display: flex;
      flex-direction: column;
      gap: 4px;
    }}
    .basket-venue {{
      font-weight: 700;
    }}
    .basket-team {{
      color: var(--muted);
      font-size: 14px;
    }}
    .basket-bar-area {{
      height: 14px;
      border-radius: 999px;
      background: #ece1ca;
      overflow: hidden;
      position: relative;
    }}
    .basket-bar {{
      height: 100%;
      border-radius: 999px;
      background: linear-gradient(90deg, #4c3611, #d0a033);
    }}
    .basket-price {{
      font-weight: 700;
      font-size: 18px;
      text-align: right;
    }}
    .basket-detail {{
      grid-column: 2 / 4;
      color: var(--muted);
      font-size: 14px;
      margin-top: -8px;
      margin-bottom: 4px;
    }}
    .source-list {{
      margin: 0;
      padding-left: 18px;
      columns: 2;
      line-height: 1.8;
    }}
    .empty-state {{
      padding: 16px 0 4px;
      color: var(--muted);
    }}
    @media (max-width: 960px) {{
      .metrics-grid {{
        grid-template-columns: repeat(2, minmax(0, 1fr));
      }}
      .two-col,
      .initiative-grid,
      .pilot-grid {{
        grid-template-columns: 1fr;
      }}
      .basket-row {{
        grid-template-columns: 1fr;
      }}
      .basket-price {{
        text-align: left;
      }}
      .basket-detail {{
        grid-column: auto;
      }}
      .source-list {{
        columns: 1;
      }}
    }}
    @media (max-width: 640px) {{
      .page {{
        width: min(100% - 20px, 1180px);
        margin: 16px auto 28px;
      }}
      .hero,
      .section {{
        padding: 22px;
        border-radius: 22px;
      }}
      .metrics-grid {{
        grid-template-columns: 1fr;
      }}
    }}
  </style>
</head>
<body>
  <div class="page">
    <section class="hero">
      <div class="eyebrow">Executive Briefing</div>
      <h1>Bruins Fan-Value Benchmark</h1>
      <div class="hero-subtitle">
        This internal briefing shows where our current Bruins and TD Garden pricing offers stand against peer venues,
        with an emphasis on simple, visible fan-value programs executives can evaluate quickly.
      </div>
      <div class="timestamp">Prepared for Bruins and TD Garden leadership on {generated_at}</div>
    </section>

    <section class="section">
      <h2>At A Glance</h2>
      <p class="section-intro">
        This internal benchmark focuses on visible, easy-to-explain pricing initiatives that leadership can compare quickly across peer venues.
      </p>
      <div class="metrics-grid">
        {summary_cards}
      </div>
    </section>

    <section class="section">
      <div class="two-col">
        <div class="callout">
          <h3>What This Means For Us</h3>
          {key_takeaways}
        </div>
        <div class="callout">
          <h3>Recommended Executive Actions</h3>
          {recommendations}
        </div>
      </div>
    </section>

    <section class="section" id="bruins">
      <h2>Our Current Bruins Snapshot</h2>
      <p class="section-intro">
        We already have a visible value position in market. The near-term opportunity is to make our current offers easier for fans to understand,
        easier to find, and easier for leadership to benchmark against peers.
      </p>
      <div class="initiative-grid">
        {td_garden_cards}
      </div>
    </section>

    <section class="section" id="comparison">
      <h2>Peer Comparison</h2>
      <p class="section-intro">
        Each row highlights the simplest version of the public peer offer. This is the level most executive conversations want first.
      </p>
      <div class="table-wrap">
        <table>
          <thead>
            <tr>
              <th>Venue</th>
              <th>Strategy Mix</th>
              <th>Headline Offer</th>
              <th>Published Price Signals</th>
              <th>Core Basket</th>
              <th>Peer Page</th>
            </tr>
          </thead>
          <tbody>
            {peer_rows}
          </tbody>
        </table>
      </div>
    </section>

    <section class="section" id="basket">
      <h2>Core Fan Basket</h2>
      <p class="section-intro">
        For consistency, we define the core basket as four staple items that appear most often across arenas. This gives us a simple,
        apples-to-apples price-perception benchmark that is easier to explain than a larger mixed menu.
      </p>
      {basket_recipe}
      {basket_section}
    </section>

    {pilot_section}

    <section class="section" id="sources">
      <h2>Peer Source Pages</h2>
      <p class="section-intro">
        Every peer entry below links back to a public team or venue page so the benchmark is easy to defend in an executive discussion.
      </p>
      {sources}
    </section>
  </div>
</body>
</html>
    """.format(
        generated_at=html.escape(generated_at),
        summary_cards=summary_cards,
        key_takeaways=render_takeaway_list(key_takeaways),
        recommendations=render_takeaway_list(recommendations),
        td_garden_cards=render_td_garden_cards(td_garden_rows),
        pilot_section=render_pilot_section(),
        peer_rows=render_peer_table(peer_rows),
        basket_recipe=render_basket_recipe(),
        basket_section=render_basket_section(baskets),
        sources=render_sources(initiative_rows),
    )


def generate_report(
    output_dir: Path,
    report_filename: str = "executive_briefing.html",
) -> Path:
    initiative_rows = load_csv_rows(output_dir / "pricing_initiatives.csv")
    menu_rows = load_csv_rows(output_dir / "menu_items.csv")
    report_html = build_report_html(initiative_rows, menu_rows, format_timestamp())
    report_path = output_dir / report_filename
    report_path.write_text(report_html, encoding="utf-8")
    return report_path
