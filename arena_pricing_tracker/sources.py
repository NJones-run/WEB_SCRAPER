from __future__ import annotations

from typing import List

from .models import VenueSource


DEFAULT_SOURCES: List[VenueSource] = [
    VenueSource(
        source_id="td_garden",
        team="Boston Bruins",
        venue="TD Garden",
        league="NHL",
        url="https://www.tdgarden.com/plan-your-visit/concessions",
        extractor="td_garden",
    ),
    VenueSource(
        source_id="mercedes_benz",
        team="Atlanta Falcons / Atlanta United",
        venue="Mercedes-Benz Stadium",
        league="NFL / MLS",
        url="https://www.mercedesbenzstadium.com/menus/atl-fan-fare",
        extractor="mercedes_benz",
    ),
    VenueSource(
        source_id="climate_pledge",
        team="Seattle Kraken",
        venue="Climate Pledge Arena",
        league="NHL",
        url="https://www.nhl.com/kraken/arena/food-and-beverage",
        extractor="kraken",
    ),
    VenueSource(
        source_id="t_mobile",
        team="Vegas Golden Knights",
        venue="T-Mobile Arena",
        league="NHL",
        url="https://www.nhl.com/goldenknights/news/all-new-vgk-locals-menu-now-available-for-all-vgk-home-games-at-t-mobile-arena",
        extractor="golden_knights",
    ),
    VenueSource(
        source_id="ball_arena",
        team="Colorado Avalanche",
        venue="Ball Arena",
        league="NHL",
        url="https://www.nhl.com/avalanche/news/legends-and-ball-arena-partner-with-colorado-avalanche-to-introduce-fan-friendly-pricing-and-new-vendors",
        extractor="avalanche",
    ),
    VenueSource(
        source_id="amerant_bank",
        team="Florida Panthers",
        venue="Amerant Bank Arena",
        league="NHL",
        url="https://www.nhl.com/panthers/arena/concessions",
        extractor="panthers",
    ),
]


def get_sources_by_id(source_ids: List[str]) -> List[VenueSource]:
    source_lookup = {source.source_id: source for source in DEFAULT_SOURCES}
    return [source_lookup[source_id] for source_id in source_ids if source_id in source_lookup]
