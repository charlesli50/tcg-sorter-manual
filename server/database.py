import sqlite3
from pathlib import Path
from typing import Any

DB_PATH = Path(__file__).parent.parent / "data" / "sorter.db"


def get_conn() -> sqlite3.Connection:
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def init_db():
    with get_conn() as conn:
        conn.executescript("""
            CREATE TABLE IF NOT EXISTS sessions (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                game TEXT DEFAULT 'mtg',
                pinned_sets TEXT,
                pile_map TEXT,
                ck_threshold REAL DEFAULT 0.50,
                started_at DATETIME DEFAULT CURRENT_TIMESTAMP
            );

            CREATE TABLE IF NOT EXISTS cards (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                game TEXT NOT NULL DEFAULT 'mtg',
                scryfall_id TEXT,
                name TEXT NOT NULL,
                set_code TEXT NOT NULL,
                collector_number TEXT NOT NULL,
                is_foil BOOLEAN DEFAULT 0,
                condition TEXT DEFAULT 'NM',
                pile TEXT NOT NULL,
                status TEXT NOT NULL,
                ck_buy_price REAL,
                logged_at DATETIME DEFAULT CURRENT_TIMESTAMP,
                session_id INTEGER REFERENCES sessions(id)
            );
        """)


def create_session(game: str, pinned_sets: str, pile_map: str, ck_threshold: float) -> int:
    with get_conn() as conn:
        cur = conn.execute(
            "INSERT INTO sessions (game, pinned_sets, pile_map, ck_threshold) VALUES (?, ?, ?, ?)",
            (game, pinned_sets, pile_map, ck_threshold),
        )
        return cur.lastrowid


def get_session(session_id: int) -> sqlite3.Row | None:
    with get_conn() as conn:
        return conn.execute("SELECT * FROM sessions WHERE id = ?", (session_id,)).fetchone()


def insert_card(
    game: str,
    scryfall_id: str | None,
    name: str,
    set_code: str,
    collector_number: str,
    is_foil: bool,
    condition: str,
    pile: str,
    status: str,
    ck_buy_price: float | None,
    session_id: int | None,
) -> int:
    with get_conn() as conn:
        cur = conn.execute(
            """INSERT INTO cards
               (game, scryfall_id, name, set_code, collector_number, is_foil,
                condition, pile, status, ck_buy_price, session_id)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
            (game, scryfall_id, name, set_code, collector_number, int(is_foil),
             condition, pile, status, ck_buy_price, session_id),
        )
        return cur.lastrowid


def get_cards(
    pile: str | None = None,
    set_code: str | None = None,
    status: str | None = None,
    name: str | None = None,
) -> list[sqlite3.Row]:
    clauses = []
    params: list[Any] = []
    if pile:
        clauses.append("pile = ?")
        params.append(pile)
    if set_code:
        clauses.append("set_code = ?")
        params.append(set_code)
    if status:
        clauses.append("status = ?")
        params.append(status)
    if name:
        clauses.append("name LIKE ?")
        params.append(f"%{name}%")

    where = ("WHERE " + " AND ".join(clauses)) if clauses else ""
    with get_conn() as conn:
        return conn.execute(
            f"""
            SELECT
                name, set_code, is_foil, status, pile,
                COUNT(*) AS count,
                MAX(ck_buy_price) AS ck_buy_price,
                MAX(logged_at) AS last_logged
            FROM cards
            {where}
            GROUP BY name, set_code, is_foil, status, pile
            ORDER BY name
            """,
            params,
        ).fetchall()


def get_stats() -> dict:
    with get_conn() as conn:
        total = conn.execute("SELECT COUNT(*) FROM cards").fetchone()[0]
        sell_value = conn.execute(
            "SELECT COALESCE(SUM(ck_buy_price), 0) FROM cards WHERE status = 'sell'"
        ).fetchone()[0]
        per_set = conn.execute(
            "SELECT set_code, COUNT(*) as cnt FROM cards GROUP BY set_code ORDER BY cnt DESC"
        ).fetchall()
        per_pile = conn.execute(
            "SELECT pile, COUNT(*) as cnt FROM cards GROUP BY pile ORDER BY cnt DESC"
        ).fetchall()
    return {
        "total": total,
        "sell_value": round(sell_value, 2),
        "per_set": [{"set_code": r["set_code"], "count": r["cnt"]} for r in per_set],
        "per_pile": [{"pile": r["pile"], "count": r["cnt"]} for r in per_pile],
    }


def get_sell_pile_cards() -> list[sqlite3.Row]:
    with get_conn() as conn:
        return conn.execute(
            "SELECT name, set_code, is_foil, COUNT(*) as qty, MAX(scryfall_id) as scryfall_id "
            "FROM cards WHERE status = 'sell' "
            "GROUP BY name, set_code, is_foil"
        ).fetchall()
