from dataclasses import dataclass, field
from typing import Any


@dataclass
class Card:
    game: str
    external_id: str
    name: str
    set_code: str
    collector_number: str
    image_url: str
    metadata: dict = field(default_factory=dict)


@dataclass
class CardRow:
    id: int
    game: str
    scryfall_id: str | None
    name: str
    set_code: str
    collector_number: str
    is_foil: bool
    condition: str
    pile: str
    status: str
    ck_buy_price: float | None
    logged_at: str
    session_id: int | None


@dataclass
class SessionRow:
    id: int
    game: str
    pinned_sets: str  # JSON string
    pile_map: str     # JSON string
    ck_threshold: float
    started_at: str
