from __future__ import annotations

import html as html_lib
import json
import re
from typing import Dict
from typing import Iterable
from typing import List
from typing import Optional
from typing import Sequence
from typing import Set
from typing import Tuple

from bs4 import BeautifulSoup

from .models import MenuItem
from .models import PricingInitiative
from .models import SourceResult
from .models import VenueSource


MONEY_RE = re.compile(r"\$(\d+(?:\.\d{1,2})?)")
PERCENT_RE = re.compile(r"(\d+(?:\.\d+)?)%")
ITEM_PRICE_LINE_RE = re.compile(
    r"(?P<item>[A-Za-z0-9&/+'()., \-]+?)\s*-\s*\$(?P<price>\d+(?:\.\d{2})?)"
)


def clean_text(value: Optional[str]) -> str:
    if not value:
        return ""
    return re.sub(r"\s+", " ", value).strip()


def normalize_spacing(value: str) -> str:
    value = clean_text(value).replace(", and ", " and ")
    return re.sub(r"\s+([,.;:])", r"\1", value)


def parse_float(value: str) -> Optional[float]:
    if not value:
        return None
    try:
        return float(value)
    except ValueError:
        return None


def split_item_list(raw_text: str) -> List[str]:
    text = clean_text(raw_text)
    text = text.replace(", and ", ", ")
    text = text.replace(" and ", ", ")
    parts = [part.strip(" .") for part in text.split(",")]
    return [part for part in parts if part]


def first_money_value(text: str) -> Tuple[str, Optional[float]]:
    match = MONEY_RE.search(text or "")
    if not match:
        return "", None
    amount = match.group(1)
    return "${0}".format(amount), parse_float(amount)


def first_percent_value(text: str) -> Tuple[str, Optional[float]]:
    match = PERCENT_RE.search(text or "")
    if not match:
        return "", None
    amount = match.group(1)
    return "{0}%".format(amount), parse_float(amount)


def get_soup(html_text: str) -> BeautifulSoup:
    return BeautifulSoup(html_text, "html.parser")


def normalize_article_text(value: str) -> str:
    text = html_lib.unescape(value)

    try:
        repaired = text.encode("latin-1").decode("utf-8")
        if repaired:
            text = repaired
    except (UnicodeEncodeError, UnicodeDecodeError):
        pass

    text = re.sub(r"\[([^\]]+)\]\(([^)]+)\)", r"\1", text)
    return clean_text(text)


def build_initiative(
    source: VenueSource,
    initiative_type: str,
    initiative_name: str,
    audience: str,
    price_text: str,
    price_value: Optional[float],
    items_included: str,
    location_scope: str,
    description: str,
    notes: str = "",
) -> PricingInitiative:
    return PricingInitiative(
        source_id=source.source_id,
        team=source.team,
        venue=source.venue,
        league=source.league,
        initiative_type=initiative_type,
        initiative_name=initiative_name,
        audience=audience,
        price_text=price_text,
        price_value=price_value,
        items_included=items_included,
        location_scope=location_scope,
        description=description,
        source_url=source.url,
        notes=notes,
    )


def build_menu_item(
    source: VenueSource,
    program_name: str,
    item_name: str,
    price_text: str,
    price_value: Optional[float],
    description: str,
) -> MenuItem:
    return MenuItem(
        source_id=source.source_id,
        team=source.team,
        venue=source.venue,
        league=source.league,
        program_name=program_name,
        item_name=item_name,
        price_text=price_text,
        price_value=price_value,
        description=description,
        source_url=source.url,
    )


def extract_td_garden(html_text: str, source: VenueSource) -> SourceResult:
    soup = get_soup(html_text)
    result = SourceResult()

    for card_id, initiative_type in (("value-menu", "value_menu"), ("value-beer", "beer_special")):
        card = soup.select_one("#{0}".format(card_id))
        if not card:
            continue

        title = clean_text(card.find(["h2", "h3"]).get_text(" ")) if card.find(["h2", "h3"]) else ""
        paragraphs = [clean_text(node.get_text(" ")) for node in card.find_all("p")]
        description = normalize_spacing(" ".join([paragraph for paragraph in paragraphs if paragraph]))
        price_text, price_value = first_money_value(title or description)
        location_match = re.search(r"at (.+?)(?:\.|$)", description, re.IGNORECASE)
        location_scope = normalize_spacing(location_match.group(1)) if location_match else ""

        if card_id == "value-menu":
            description = re.sub(
                r"\s*For more concessions information, ask our TD Garden chat bot\.?",
                "",
                description,
                flags=re.IGNORECASE,
            ).strip()
        elif card_id == "value-beer":
            description = "TD Garden's $5 beer location varies by event and is promoted in the TD Garden Hub app."

        description = normalize_spacing(description)

        result.initiatives.append(
            build_initiative(
                source=source,
                initiative_type=initiative_type,
                initiative_name=title,
                audience="all fans",
                price_text=price_text,
                price_value=price_value,
                items_included="select food and beverage items" if card_id == "value-menu" else "beer",
                location_scope=location_scope,
                description=description,
            )
        )

    return result


def extract_mercedes_benz(html_text: str, source: VenueSource) -> SourceResult:
    soup = get_soup(html_text)
    result = SourceResult()
    program_name = clean_text(soup.select_one("h1.menu__header").get_text(" ")) if soup.select_one("h1.menu__header") else "ATL Fan Fare"

    for node in soup.select("div.menu__item"):
        name_node = node.find("h4")
        price_node = node.select_one(".menu__item__price")
        if not name_node or not price_node:
            continue

        item_name = clean_text(name_node.get_text(" "))
        raw_price = clean_text(price_node.get_text(" "))
        price_value = parse_float(raw_price)
        description = ""

        copy_wrapper = node.select_one(".menu_item_copy > div")
        if copy_wrapper:
            description_parts = []
            for child in copy_wrapper.find_all("div", recursive=False):
                classes = child.get("class", [])
                if "menu_item_title--wrapper" in classes:
                    continue
                child_text = clean_text(child.get_text(" "))
                if not child_text or child_text.lower() == "vegetarian":
                    continue
                description_parts.append(child_text)
            description = " ".join(description_parts)

        result.menu_items.append(
            build_menu_item(
                source=source,
                program_name=program_name,
                item_name=item_name,
                price_text="${0}".format(raw_price),
                price_value=price_value,
                description=description,
            )
        )

    priced_items = [item for item in result.menu_items if item.price_value is not None]
    if priced_items:
        sorted_items = sorted(priced_items, key=lambda item: (item.price_value or 0.0, item.item_name))
        cheapest = sorted_items[0].price_value
        highest = sorted_items[-1].price_value
        preview_items = ", ".join([item.item_name for item in sorted_items[:8]])
        result.initiatives.append(
            build_initiative(
                source=source,
                initiative_type="value_menu",
                initiative_name=program_name,
                audience="all fans",
                price_text="${0:.2f} - ${1:.2f}".format(cheapest or 0.0, highest or 0.0),
                price_value=cheapest,
                items_included=preview_items,
                location_scope="Official ATL Fan Fare menu page",
                description="Structured menu scrape from the official ATL Fan Fare page.",
                notes="See menu_items output for individual item pricing.",
            )
        )

    return result


def dedupe_menu_items(items: Sequence[MenuItem]) -> List[MenuItem]:
    seen = set()  # type: Set[Tuple[str, str, Optional[float]]]
    unique_items = []
    for item in items:
        key = (item.program_name, item.item_name, item.price_value)
        if key in seen:
            continue
        seen.add(key)
        unique_items.append(item)
    return unique_items


def extract_kraken(html_text: str, source: VenueSource) -> SourceResult:
    soup = get_soup(html_text)
    result = SourceResult()
    text = clean_text(soup.get_text("\n"))

    discount_match = re.search(
        r"Full and Half-Season Ticket Members unlock (?P<discount>\d+%) off every food and beverage purchase .*? during all Kraken home games",
        text,
        re.IGNORECASE,
    )
    if discount_match:
        price_text, price_value = first_percent_value(discount_match.group(0))
        result.initiatives.append(
            build_initiative(
                source=source,
                initiative_type="member_discount",
                initiative_name="Season Ticket Member Food and Beverage Discount",
                audience="full- and half-season ticket members",
                price_text=price_text,
                price_value=price_value,
                items_included="all food and beverage purchases",
                location_scope="Climate Pledge Arena during Kraken home games",
                description=clean_text(discount_match.group(0)),
            )
        )

    if "Value Food & Beverage Under $10 Menu" in text:
        menu_items = []
        for node in soup.find_all(["p", "li"]):
            line = clean_text(node.get_text(" "))
            match = ITEM_PRICE_LINE_RE.fullmatch(line)
            if not match:
                continue
            item_name = clean_text(match.group("item"))
            price_value = parse_float(match.group("price"))
            if not item_name or price_value is None or price_value > 10.0:
                continue
            menu_items.append(
                build_menu_item(
                    source=source,
                    program_name="Value Food & Beverage Under $10 Menu",
                    item_name=item_name,
                    price_text="${0}".format(match.group("price")),
                    price_value=price_value,
                    description="Under-$10 menu item",
                )
            )

        result.menu_items.extend(dedupe_menu_items(menu_items))
        item_preview = ", ".join([item.item_name for item in result.menu_items[:10]])
        result.initiatives.append(
            build_initiative(
                source=source,
                initiative_type="value_menu",
                initiative_name="Value Food & Beverage Under $10 Menu",
                audience="all fans",
                price_text="$10.00 or less",
                price_value=10.0,
                items_included=item_preview,
                location_scope="Climate Pledge Arena",
                description="Official arena page advertises food and beer options priced under $10.",
                notes="Item-level entries reflect distinct items detected on the official page.",
            )
        )

    return result


def iter_json_objects(value: object) -> Iterable[Dict[str, object]]:
    if isinstance(value, list):
        for item in value:
            for nested in iter_json_objects(item):
                yield nested
        return
    if isinstance(value, dict):
        yield value
        graph = value.get("@graph")
        if isinstance(graph, list):
            for item in graph:
                for nested in iter_json_objects(item):
                    yield nested


def extract_article_body(soup: BeautifulSoup) -> str:
    for script in soup.find_all("script", attrs={"type": re.compile("ld\\+json")}):
        raw_content = script.string or script.get_text()
        raw_content = clean_text(raw_content)
        if not raw_content:
            continue
        try:
            data = json.loads(raw_content)
        except json.JSONDecodeError:
            continue
        for item in iter_json_objects(data):
            article_body = item.get("articleBody")
            if isinstance(article_body, str) and article_body.strip():
                return normalize_article_text(article_body)

    return clean_text(soup.get_text("\n"))


def extract_golden_knights(html_text: str, source: VenueSource) -> SourceResult:
    soup = get_soup(html_text)
    result = SourceResult()
    body = clean_text(extract_article_body(soup))

    value_match = re.search(
        r"(?:The )?VGK Locals Menu now features (?P<items>.+?) for \$(?P<price>\d+(?:\.\d{2})?) per item",
        body,
        re.IGNORECASE,
    )
    if value_match:
        price_value = parse_float(value_match.group("price"))
        item_list = split_item_list(value_match.group("items"))
        for item_name in item_list:
            result.menu_items.append(
                build_menu_item(
                    source=source,
                    program_name="VGK Locals Menu",
                    item_name=item_name,
                    price_text="${0}".format(value_match.group("price")),
                    price_value=price_value,
                    description="Value menu item",
                )
            )
        result.initiatives.append(
            build_initiative(
                source=source,
                initiative_type="value_menu",
                initiative_name="VGK Locals Menu",
                audience="all fans",
                price_text="${0} per item".format(value_match.group("price")),
                price_value=price_value,
                items_included=", ".join(item_list),
                location_scope="T-Mobile Arena",
                description=clean_text(value_match.group(0)),
            )
        )

    discount_match = re.search(
        r"Season Ticket Members will receive (?P<discount>\d+%) off all concession items",
        body,
        re.IGNORECASE,
    )
    if discount_match:
        price_text, price_value = first_percent_value(discount_match.group(0))
        result.initiatives.append(
            build_initiative(
                source=source,
                initiative_type="member_discount",
                initiative_name="Season Ticket Member Concessions Discount",
                audience="season ticket members",
                price_text=price_text,
                price_value=price_value,
                items_included="all concession items",
                location_scope="T-Mobile Arena",
                description=clean_text(discount_match.group(0)),
            )
        )

    result.menu_items = dedupe_menu_items(result.menu_items)
    return result


def extract_avalanche(html_text: str, source: VenueSource) -> SourceResult:
    soup = get_soup(html_text)
    result = SourceResult()
    body = clean_text(extract_article_body(soup))

    value_match = re.search(
        r"\$(?P<price>\d+(?:\.\d{1,2})?) items include (?P<items>.+?)\.",
        body,
        re.IGNORECASE,
    )
    if value_match:
        price_value = parse_float(value_match.group("price"))
        item_list = split_item_list(value_match.group("items"))
        for item_name in item_list:
            result.menu_items.append(
                build_menu_item(
                    source=source,
                    program_name="Ball Arena Fan-Friendly Concessions",
                    item_name=item_name,
                    price_text="${0}".format(value_match.group("price")),
                    price_value=price_value,
                    description="Fan-friendly concession item",
                )
            )
        result.initiatives.append(
            build_initiative(
                source=source,
                initiative_type="value_menu",
                initiative_name="Ball Arena Fan-Friendly Concessions",
                audience="all fans",
                price_text="${0}".format(value_match.group("price")),
                price_value=price_value,
                items_included=", ".join(item_list),
                location_scope="Ball Arena",
                description=clean_text(value_match.group(0)),
            )
        )

    beer_match = re.search(
        r"20-ounce domestic drafts [–—-] (?P<beers>.+?) [–—-] will be \$(?P<price>\d+(?:\.\d{1,2})?) at (?P<location>.+?)\.",
        body,
        re.IGNORECASE,
    )
    if beer_match:
        price_value = parse_float(beer_match.group("price"))
        beer_list = split_item_list(beer_match.group("beers"))
        for beer_name in beer_list:
            result.menu_items.append(
                build_menu_item(
                    source=source,
                    program_name="Ball Arena Fan-Friendly Drafts",
                    item_name=beer_name,
                    price_text="${0}".format(beer_match.group("price")),
                    price_value=price_value,
                    description="Domestic draft beer special",
                )
            )
        result.initiatives.append(
            build_initiative(
                source=source,
                initiative_type="beer_special",
                initiative_name="Ball Arena Fan-Friendly Drafts",
                audience="all fans",
                price_text="${0}".format(beer_match.group("price")),
                price_value=price_value,
                items_included=", ".join(beer_list),
                location_scope=clean_text(beer_match.group("location")),
                description=clean_text(beer_match.group(0)),
            )
        )

    result.menu_items = dedupe_menu_items(result.menu_items)
    return result


def extract_panthers(html_text: str, source: VenueSource) -> SourceResult:
    soup = get_soup(html_text)
    result = SourceResult()
    text = clean_text(soup.get_text("\n"))

    meal_match = re.search(
        r"Fans can now purchase from a \$(?P<price>\d+(?:\.\d{2})?) meal deal .*? select two food items and one beverage .*? including: (?P<items>.+?) Participating games include:",
        text,
        re.IGNORECASE,
    )
    if meal_match:
        price_value = parse_float(meal_match.group("price"))
        location_match = re.search(
            r"This meal deal menu will be available at (?P<location>.+?)\. No other discounts can apply",
            text,
            re.IGNORECASE,
        )
        location_scope = clean_text(location_match.group("location")) if location_match else ""
        result.initiatives.append(
            build_initiative(
                source=source,
                initiative_type="bundle",
                initiative_name="Amerant Bank Arena Meal Deal",
                audience="all fans at select games",
                price_text="${0}".format(meal_match.group("price")),
                price_value=price_value,
                items_included=clean_text(meal_match.group("items")),
                location_scope=location_scope,
                description=clean_text(meal_match.group(0)),
            )
        )

    return result


EXTRACTOR_MAP = {
    "td_garden": extract_td_garden,
    "mercedes_benz": extract_mercedes_benz,
    "kraken": extract_kraken,
    "golden_knights": extract_golden_knights,
    "avalanche": extract_avalanche,
    "panthers": extract_panthers,
}
