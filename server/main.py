import csv
import io
import json
from contextlib import asynccontextmanager
from typing import Annotated

from fastapi import FastAPI, HTTPException, Query, WebSocket, WebSocketDisconnect
from fastapi.responses import Response, StreamingResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

from server import database as db
from server.cards.scryfall import MtgCardSource
from server.pricing.cardkingdom import CardKingdomPriceSource
from server.sorter import get_default_pile

card_source = MtgCardSource()
price_source = CardKingdomPriceSource()

# session_id → list of connected websockets
_ws_connections: dict[int, list[WebSocket]] = {}


@asynccontextmanager
async def lifespan(app: FastAPI):
    db.init_db()
    yield


app = FastAPI(lifespan=lifespan)


# --- Session ---

class SessionCreate(BaseModel):
    game: str = "mtg"
    pinned_sets: dict[str, str]  # {"1": "mh3", "2": "bro"}
    pile_map: dict[str, str]     # {"mh3": "Box A"}
    ck_threshold: float = 0.50


@app.post("/api/session")
def create_session(body: SessionCreate):
    if price_source.is_stale():
        price_source.refresh()
    session_id = db.create_session(
        game=body.game,
        pinned_sets=json.dumps(body.pinned_sets),
        pile_map=json.dumps({k.lower(): v for k, v in body.pile_map.items()}),
        ck_threshold=body.ck_threshold,
    )
    return {"session_id": session_id}


@app.get("/api/sets")
def get_sets():
    return card_source.get_sets()


@app.get("/api/last-session-config")
def last_session_config():
    with db.get_conn() as conn:
        row = conn.execute(
            "SELECT id, pinned_sets, pile_map, ck_threshold FROM sessions ORDER BY id DESC LIMIT 1"
        ).fetchone()
    if row is None:
        return {}
    return {
        "session_id": row["id"],
        "pinned_sets": json.loads(row["pinned_sets"] or "{}"),
        "pile_map": json.loads(row["pile_map"] or "{}"),
        "ck_threshold": row["ck_threshold"],
    }


class SessionUpdate(BaseModel):
    pinned_sets: dict[str, str]
    pile_map: dict[str, str]
    ck_threshold: float


@app.patch("/api/session/{session_id}")
def update_session(session_id: int, body: SessionUpdate):
    with db.get_conn() as conn:
        conn.execute(
            "UPDATE sessions SET pinned_sets=?, pile_map=?, ck_threshold=? WHERE id=?",
            (
                json.dumps(body.pinned_sets),
                json.dumps({k.lower(): v for k, v in body.pile_map.items()}),
                body.ck_threshold,
                session_id,
            ),
        )
    return {"ok": True}


# --- Card lookup ---

@app.get("/api/card/{set_code}/{collector_number}")
def get_card(set_code: str, collector_number: str, session_id: int | None = None):
    card = card_source.lookup(set_code, collector_number)
    if card is None:
        raise HTTPException(status_code=404, detail="Card not found")

    threshold = 0.50
    if session_id:
        session = db.get_session(session_id)
        if session:
            threshold = session["ck_threshold"]

    def ck_info(is_foil: bool) -> dict:
        price = price_source.get_buy_price(card, is_foil)
        buying = price_source.is_buying(card, is_foil)
        return {
            "buy_price": price,
            "is_buying": buying and (price or 0) >= threshold,
        }

    return {
        "game": card.game,
        "scryfall_id": card.external_id,
        "name": card.name,
        "set_code": card.set_code,
        "collector_number": card.collector_number,
        "image_url": card.image_url,
        "rarity": card.metadata.get("rarity"),
        "set_name": card.metadata.get("set_name"),
        "mana_cost": card.metadata.get("mana_cost"),
        "type_line": card.metadata.get("type_line"),
        "ck": {
            "nonfoil": ck_info(False),
            "foil": ck_info(True),
        },
    }


# --- Sort a card ---

class SortCard(BaseModel):
    session_id: int
    scryfall_id: str | None = None
    name: str
    set_code: str
    collector_number: str
    is_foil: bool = False
    condition: str = "NM"
    pile: str
    status: str  # 'sorted' | 'keep' | 'sell'
    ck_buy_price: float | None = None
    game: str = "mtg"


@app.post("/api/sort")
async def sort_card(body: SortCard):
    card_id = db.insert_card(
        game=body.game,
        scryfall_id=body.scryfall_id,
        name=body.name,
        set_code=body.set_code,
        collector_number=body.collector_number,
        is_foil=body.is_foil,
        condition=body.condition,
        pile=body.pile,
        status=body.status,
        ck_buy_price=body.ck_buy_price,
        session_id=body.session_id,
    )

    stats = db.get_stats()
    event = {
        "type": "card_logged",
        "card": {
            "id": card_id,
            "name": body.name,
            "set_code": body.set_code,
            "collector_number": body.collector_number,
            "is_foil": body.is_foil,
            "pile": body.pile,
            "status": body.status,
            "ck_buy_price": body.ck_buy_price,
        },
        "session_stats": {"total": stats["total"], "sell_value": stats["sell_value"]},
    }

    for ws in list(_ws_connections.get(body.session_id, [])):
        try:
            await ws.send_json(event)
        except Exception:
            pass

    return {"id": card_id}


# --- WebSocket ---

@app.websocket("/ws/session/{session_id}")
async def ws_session(websocket: WebSocket, session_id: int):
    await websocket.accept()
    _ws_connections.setdefault(session_id, []).append(websocket)
    try:
        while True:
            await websocket.receive_text()
    except WebSocketDisconnect:
        pass
    finally:
        conns = _ws_connections.get(session_id, [])
        if websocket in conns:
            conns.remove(websocket)


# --- Dashboard ---

@app.delete("/api/cards/{card_id}")
def delete_card(card_id: int):
    with db.get_conn() as conn:
        row = conn.execute("SELECT * FROM cards WHERE id = ?", (card_id,)).fetchone()
        if row is None:
            raise HTTPException(status_code=404, detail="Card not found")
        conn.execute("DELETE FROM cards WHERE id = ?", (card_id,))
    return dict(row)


@app.get("/api/cards")
def list_cards(
    pile: str | None = None,
    set_code: str | None = None,
    status: str | None = None,
    name: str | None = None,
):
    rows = db.get_cards(pile=pile, set_code=set_code, status=status, name=name)
    return [dict(r) for r in rows]


@app.get("/api/stats")
def get_stats():
    return db.get_stats()


# --- Export ---

@app.get("/api/export/sell-csv")
def export_sell_csv():
    rows = db.get_sell_pile_cards()
    scryfall_set_names = {s["code"]: s["name"] for s in card_source.get_sets()}
    buf = io.StringIO()
    writer = csv.writer(buf)
    writer.writerow(["Title", "Edition", "Foil", "Qty"])
    for row in rows:
        sid = row["scryfall_id"]
        edition = (
            price_source.get_edition(sid)
            or scryfall_set_names.get(row["set_code"].lower())
            or row["set_code"]
        )
        # Strip back face for DFCs — but not split cards (Fire // Ice)
        name = row["name"]
        if " // " in name and card_source.get_layout(sid) != "split":
            name = name.split(" // ")[0]
        # Append Token suffix before variation
        if card_source.is_token(sid):
            name = f"{name} Token"
        # Append CK variation (handles both basic lands and frame variants)
        variation = price_source.get_variation(sid)
        if variation:
            name = f"{name} ({variation})"
        writer.writerow([
            name,
            edition,
            "true" if row["is_foil"] else "false",
            row["qty"],
        ])
    buf.seek(0)
    return StreamingResponse(
        iter([buf.getvalue()]),
        media_type="text/csv",
        headers={"Content-Disposition": "attachment; filename=sell_list.csv"},
    )


# --- Serve frontend ---
app.mount("/", StaticFiles(directory="frontend", html=True), name="frontend")
