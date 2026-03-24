from __future__ import annotations

from dataclasses import asdict
from dataclasses import dataclass
from dataclasses import field
from typing import Dict
from typing import List
from typing import Optional


@dataclass(frozen=True)
class VenueSource:
    source_id: str
    team: str
    venue: str
    league: str
    url: str
    extractor: str


@dataclass
class PricingInitiative:
    source_id: str
    team: str
    venue: str
    league: str
    initiative_type: str
    initiative_name: str
    audience: str
    price_text: str
    price_value: Optional[float]
    items_included: str
    location_scope: str
    description: str
    source_url: str
    notes: str = ""

    def to_dict(self) -> Dict[str, object]:
        return asdict(self)


@dataclass
class MenuItem:
    source_id: str
    team: str
    venue: str
    league: str
    program_name: str
    item_name: str
    price_text: str
    price_value: Optional[float]
    description: str
    source_url: str

    def to_dict(self) -> Dict[str, object]:
        return asdict(self)


@dataclass
class SourceResult:
    initiatives: List[PricingInitiative] = field(default_factory=list)
    menu_items: List[MenuItem] = field(default_factory=list)

    def extend(self, other: "SourceResult") -> None:
        self.initiatives.extend(other.initiatives)
        self.menu_items.extend(other.menu_items)
