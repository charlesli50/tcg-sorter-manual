import json
import sqlite3


def get_default_pile(session_row: sqlite3.Row, set_code: str) -> str:
    try:
        pile_map = json.loads(session_row["pile_map"] or "{}")
    except Exception:
        pile_map = {}
    return pile_map.get(set_code.lower(), pile_map.get(set_code.upper(), "unsorted"))
