import json
import time
from pathlib import Path
import httpx
from server.pricing.base import BasePriceSource
from server.models import Card

CACHE_PATH = Path(__file__).parent.parent.parent / "data" / "ck_pricelist_cache.json"
CK_API_URL = "https://api.cardkingdom.com/api/v2/pricelist"
CACHE_TTL_SECONDS = 86400  # 24 hours


class CardKingdomPriceSource(BasePriceSource):
    def __init__(self):
        self._index: dict[str, dict] = {}
        self._loaded_at: float = 0.0
        self._try_load_cache()

    def _try_load_cache(self):
        if not CACHE_PATH.exists():
            return
        try:
            with open(CACHE_PATH, encoding="utf-8") as f:
                cached = json.load(f)
            ts = cached.get("fetched_at", 0)
            if time.time() - ts < CACHE_TTL_SECONDS:
                self._build_index(cached["data"])
                self._loaded_at = ts
        except Exception:
            pass

    def refresh(self):
        try:
            resp = httpx.get(CK_API_URL, timeout=30)
            resp.raise_for_status()
            payload = resp.json()
            data = payload.get("data", [])
            to_cache = {"fetched_at": time.time(), "data": data}
            CACHE_PATH.parent.mkdir(exist_ok=True)
            with open(CACHE_PATH, "w", encoding="utf-8") as f:
                json.dump(to_cache, f)
            self._build_index(data)
            self._loaded_at = to_cache["fetched_at"]
        except Exception as e:
            print(f"[CK] pricelist refresh failed: {e}")

    def is_stale(self) -> bool:
        return time.time() - self._loaded_at >= CACHE_TTL_SECONDS

    def _build_index(self, data: list[dict]):
        # Index as {scryfall_id: {False: nonfoil_entry, True: foil_entry}}
        self._index = {}
        for entry in data:
            sid = entry.get("scryfall_id")
            if not sid:
                continue
            is_foil = entry.get("is_foil", "false").lower() == "true"
            self._index.setdefault(sid, {})[is_foil] = entry

    def _entry(self, card: Card, is_foil: bool) -> dict | None:
        return self._index.get(card.external_id, {}).get(is_foil)

    def get_edition(self, scryfall_id: str) -> str | None:
        entries = self._index.get(scryfall_id, {})
        for entry in entries.values():
            return entry.get("edition")
        return None

    def get_variation(self, scryfall_id: str) -> str | None:
        entries = self._index.get(scryfall_id, {})
        for entry in entries.values():
            v = entry.get("variation", "")
            return v if v else None
        return None

    def get_buy_price(self, card: Card, is_foil: bool = False) -> float | None:
        entry = self._entry(card, is_foil)
        if entry is None:
            return None
        raw = entry.get("price_buy")
        try:
            return float(raw) if raw is not None else None
        except (ValueError, TypeError):
            return None

    def is_buying(self, card: Card, is_foil: bool = False) -> bool:
        entry = self._entry(card, is_foil)
        if entry is None:
            return False
        return (entry.get("qty_buying") or 0) > 0
