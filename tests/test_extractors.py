from arena_pricing_tracker.extractors import extract_avalanche
from arena_pricing_tracker.extractors import extract_golden_knights
from arena_pricing_tracker.extractors import extract_kraken
from arena_pricing_tracker.extractors import extract_mercedes_benz
from arena_pricing_tracker.extractors import extract_panthers
from arena_pricing_tracker.extractors import extract_td_garden
from arena_pricing_tracker.models import VenueSource
from arena_pricing_tracker.report import build_report_html
from arena_pricing_tracker.report import compute_basket_results


TD_GARDEN_SOURCE = VenueSource(
    source_id="td_garden",
    team="Boston Bruins",
    venue="TD Garden",
    league="NHL",
    url="https://example.com/td-garden",
    extractor="td_garden",
)

MERCEDES_SOURCE = VenueSource(
    source_id="mercedes_benz",
    team="Atlanta Falcons / Atlanta United",
    venue="Mercedes-Benz Stadium",
    league="NFL / MLS",
    url="https://example.com/mercedes",
    extractor="mercedes_benz",
)

KRAKEN_SOURCE = VenueSource(
    source_id="climate_pledge",
    team="Seattle Kraken",
    venue="Climate Pledge Arena",
    league="NHL",
    url="https://example.com/kraken",
    extractor="kraken",
)

GOLDEN_KNIGHTS_SOURCE = VenueSource(
    source_id="t_mobile",
    team="Vegas Golden Knights",
    venue="T-Mobile Arena",
    league="NHL",
    url="https://example.com/vgk",
    extractor="golden_knights",
)

AVALANCHE_SOURCE = VenueSource(
    source_id="ball_arena",
    team="Colorado Avalanche",
    venue="Ball Arena",
    league="NHL",
    url="https://example.com/avalanche",
    extractor="avalanche",
)

PANTHERS_SOURCE = VenueSource(
    source_id="amerant_bank",
    team="Florida Panthers",
    venue="Amerant Bank Arena",
    league="NHL",
    url="https://example.com/panthers",
    extractor="panthers",
)


def test_extract_td_garden_promos():
    html = """
    <div class="promo-card" id="value-menu">
      <h3>$5 Value Menu</h3>
      <p>TD Garden offers a $5 Value Menu featuring select food and beverage items at Hub Hot Dog Level 4 Loge 14 and Hub Hot Dog Level 7 Balcony Section 324. For more concessions information, ask our TD Garden chat bot.</p>
    </div>
    <div class="promo-card" id="value-beer">
      <h3>$5 Value Beer</h3>
      <p>Want to know where TD Garden's $5 Beer is located? Download the app.</p>
    </div>
    """

    result = extract_td_garden(html, TD_GARDEN_SOURCE)

    assert len(result.initiatives) == 2
    assert result.initiatives[0].price_value == 5.0
    assert "Hub Hot Dog" in result.initiatives[0].location_scope
    assert "chat bot" not in result.initiatives[0].description
    assert "TD Garden Hub app" in result.initiatives[1].description


def test_extract_mercedes_benz_menu_items():
    html = """
    <h1 class="menu__header">ATL Fan Fare</h1>
    <div class="menu__item">
      <div class="menu__item__title">
        <div class="menu_item_copy">
          <div>
            <div class="menu_item_title--wrapper"><h4>Classic Hot Dog</h4></div>
          </div>
          <div class="menu__item__price">2.00</div>
        </div>
      </div>
    </div>
    <div class="menu__item">
      <div class="menu__item__title">
        <div class="menu_item_copy">
          <div>
            <div class="menu_item_title--wrapper"><h4>Cheese Nachos</h4></div>
            <div>Freshly prepared</div>
          </div>
          <div class="menu__item__price">3.00</div>
        </div>
      </div>
    </div>
    """

    result = extract_mercedes_benz(html, MERCEDES_SOURCE)

    assert len(result.menu_items) == 2
    assert result.menu_items[0].price_value == 2.0
    assert result.initiatives[0].initiative_name == "ATL Fan Fare"


def test_extract_kraken_under_ten_menu_and_discount():
    html = """
    <p>Full and Half-Season Ticket Members unlock 25% off every food and beverage purchase at Climate Pledge Arena during all Kraken home games.</p>
    <h1>Value Food &amp; Beverage Under $10 Menu</h1>
    <p>Fletcher's All Beef Dog - $8.99</p>
    <p>20oz Rotating Value Draft - $9.99</p>
    """

    result = extract_kraken(html, KRAKEN_SOURCE)

    assert len(result.initiatives) == 2
    assert any(item.item_name == "Fletcher's All Beef Dog" for item in result.menu_items)
    assert any(initiative.price_text == "25%" for initiative in result.initiatives)


def test_extract_golden_knights_from_jsonld():
    html = """
    <script type="application/ld+json">
    {
      "@type": "NewsArticle",
      "articleBody": "The VGK Locals Menu now features popcorn, fountain soda, bottled water, pretzels, nachos and hot dogs for $5.50 per item. Season Ticket Members will receive 10% off all concession items."
    }
    </script>
    """

    result = extract_golden_knights(html, GOLDEN_KNIGHTS_SOURCE)

    assert len(result.initiatives) == 2
    assert any(item.item_name == "popcorn" for item in result.menu_items)
    assert any(initiative.price_text == "10%" for initiative in result.initiatives)


def test_extract_avalanche_from_jsonld():
    html = """
    <script type="application/ld+json">
    {
      "@type": "NewsArticle",
      "articleBody": "$5 items include hot dogs, popcorn, candy, chips, fries, pretzels, and fountain soda. Also, 20-ounce domestic drafts - Coors, Coors Light, Michelob Ultra, and Avalanche Ale - will be $10 at nearly all food stands."
    }
    </script>
    """

    result = extract_avalanche(html, AVALANCHE_SOURCE)

    assert len(result.initiatives) == 2
    assert any(item.item_name == "hot dogs" for item in result.menu_items)
    assert any(initiative.initiative_type == "beer_special" for initiative in result.initiatives)


def test_extract_panthers_meal_deal():
    html = """
    <p>Fans can now purchase from a $19.93 meal deal for select games during the 2025-26 regular season. This menu gives fans the opportunity to select two food items and one beverage for just $19.93 including: hot dog, pretzel, nachos, popcorn, water (Dasani), soda. Participating games include:</p>
    <p><em>This meal deal menu will be available at all Coca Cola concession stands throughout Amerant Bank Arena. No other discounts can apply to this offer.</em></p>
    """

    result = extract_panthers(html, PANTHERS_SOURCE)

    assert len(result.initiatives) == 1
    assert result.initiatives[0].price_value == 19.93
    assert "Coca Cola concession stands" in result.initiatives[0].location_scope


def test_compute_basket_results():
    menu_rows = [
        {"venue": "Venue A", "team": "Team A", "item_name": "Classic Hot Dog", "price_value": "5.0"},
        {"venue": "Venue A", "team": "Team A", "item_name": "Soft Pretzel", "price_value": "4.0"},
        {"venue": "Venue A", "team": "Team A", "item_name": "Popcorn", "price_value": "3.0"},
        {"venue": "Venue A", "team": "Team A", "item_name": "Regular Soda", "price_value": "2.0"},
        {"venue": "Venue B", "team": "Team B", "item_name": "Classic Hot Dog", "price_value": "5.0"},
    ]

    baskets = compute_basket_results(menu_rows)

    assert len(baskets) == 1
    assert baskets[0].venue == "Venue A"
    assert baskets[0].total_price == 14.0


def test_build_report_html_contains_key_sections():
    initiative_rows = [
        {
            "source_id": "td_garden",
            "team": "Boston Bruins",
            "venue": "TD Garden",
            "league": "NHL",
            "initiative_type": "value_menu",
            "initiative_name": "$5 Value Menu",
            "audience": "all fans",
            "price_text": "$5",
            "price_value": "5.0",
            "items_included": "select food items",
            "location_scope": "Level 4 and Level 7",
            "description": "Visible value menu. For more concessions information, ask our TD Garden chat bot.",
            "source_url": "https://example.com/td",
            "notes": "",
        }
    ]
    menu_rows = [
        {
            "source_id": "td",
            "team": "Boston Bruins",
            "venue": "TD Garden",
            "league": "NHL",
            "program_name": "Menu",
            "item_name": "Classic Hot Dog",
            "price_text": "$5.00",
            "price_value": "5.0",
            "description": "",
            "source_url": "https://example.com/td",
        },
        {
            "source_id": "td",
            "team": "Boston Bruins",
            "venue": "TD Garden",
            "league": "NHL",
            "program_name": "Menu",
            "item_name": "Super Pretzel",
            "price_text": "$5.00",
            "price_value": "5.0",
            "description": "",
            "source_url": "https://example.com/td",
        },
        {
            "source_id": "td",
            "team": "Boston Bruins",
            "venue": "TD Garden",
            "league": "NHL",
            "program_name": "Menu",
            "item_name": "Fresh Popped Popcorn",
            "price_text": "$5.00",
            "price_value": "5.0",
            "description": "",
            "source_url": "https://example.com/td",
        },
        {
            "source_id": "td",
            "team": "Boston Bruins",
            "venue": "TD Garden",
            "league": "NHL",
            "program_name": "Menu",
            "item_name": "Regular Soda",
            "price_text": "$5.00",
            "price_value": "5.0",
            "description": "",
            "source_url": "https://example.com/td",
        },
    ]

    report_html = build_report_html(initiative_rows, menu_rows, "March 23, 2026 at 04:30 PM")

    assert "Bruins Fan-Value Benchmark" in report_html
    assert "Our Current Bruins Snapshot" in report_html
    assert "Recommended Pilot" in report_html
    assert "Core Fan Basket" in report_html
    assert "Prepared for Bruins and TD Garden leadership" in report_html
    assert "chat bot" not in report_html
