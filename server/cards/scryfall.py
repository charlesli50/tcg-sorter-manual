import json
from pathlib import Path
from server.cards.base import BaseCardSource
from server.models import Card

BULK_PATH = Path(__file__).parent.parent.parent / "data" / "scryfall_bulk.json"


class MtgCardSource(BaseCardSource):
    def __init__(self):
        self._index: dict[tuple[str, str], dict] = {}
        self._sets: list[dict] = []
        self._token_ids: set[str] = set()
        self._layouts: dict[str, str] = {}
        if BULK_PATH.exists():
            self._load()

    def _load(self):
        with open(BULK_PATH, encoding="utf-8") as f:
            cards = json.load(f)

        seen_sets: dict[str, dict] = {}
        for card in cards:
            key = (card["set"].lower(), card["collector_number"])
            self._index[key] = card
            layout = card.get("layout", "")
            self._layouts[card["id"]] = layout
            if layout == "token":
                self._token_ids.add(card["id"])
            set_code = card["set"].lower()
            if set_code not in seen_sets:
                seen_sets[set_code] = {
                    "code": set_code,
                    "name": card.get("set_name", set_code),
                    "released_at": card.get("released_at", ""),
                }

        self._sets = sorted(seen_sets.values(), key=lambda s: s["released_at"], reverse=True)

    def is_token(self, scryfall_id: str) -> bool:
        return scryfall_id in self._token_ids

    def get_layout(self, scryfall_id: str) -> str:
        return self._layouts.get(scryfall_id, "")

    def lookup(self, set_code: str, collector_number: str) -> Card | None:
        raw = self._index.get((set_code.lower(), collector_number))
        if raw is None:
            return None
        return self._to_card(raw)

    def get_sets(self) -> list[dict]:
        return self._sets

    def _to_card(self, raw: dict) -> Card:
        image_url = ""
        if "image_uris" in raw:
            image_url = raw["image_uris"].get("normal", "")
        elif "card_faces" in raw and raw["card_faces"]:
            face = raw["card_faces"][0]
            image_url = face.get("image_uris", {}).get("normal", "")

        return Card(
            game="mtg",
            external_id=raw["id"],
            name=raw["name"],
            set_code=raw["set"].lower(),
            collector_number=raw["collector_number"],
            image_url=image_url,
            metadata={
                "rarity": raw.get("rarity", ""),
                "set_name": raw.get("set_name", ""),
                "mana_cost": raw.get("mana_cost", ""),
                "type_line": raw.get("type_line", ""),
            },
        )
