# TCG Sorter (Manual)

A local, keyboard-driven web app for cataloguing and sorting Magic: the Gathering collections. Scan or type a card's set code and collector number, get instant card info and Card Kingdom buy prices, then assign it to a physical pile with a single keypress.

> **Status: functional but incomplete.** Core sorting and export workflows work end-to-end; some features (multi-game support, advanced filtering) are still rough or missing.

## What it does

- **Card lookup** — fetches card data from a local Scryfall bulk-data cache; no per-card API calls during sorting
- **CK pricing** — scrapes Card Kingdom's buylist and shows the buy price alongside each card; highlights cards above a configurable threshold
- **Pile assignment** — map sets to named physical boxes/piles; each scanned card is auto-routed to its pile
- **Session management** — create sorting sessions with pinned sets and a pile map; sessions persist in SQLite
- **Dashboard** — review all logged cards, filter by pile/set/status, delete mistakes
- **Sell-list export** — export cards marked for selling as a CK-compatible CSV (handles DFCs, tokens, frame variants)
- **Live updates** — dashboard reflects new cards in real time via WebSocket

## Stack

| Layer | Tech |
|-------|------|
| Backend | Python 3.13, FastAPI, SQLite |
| Frontend | Vanilla JS, single-page HTML |
| Card data | Scryfall bulk data (local cache) |
| Pricing | Card Kingdom buylist (scraped on demand) |

## Setup

```bash
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt

# Download Scryfall bulk data (~260 MB, one-time)
python scripts/download_scryfall.py

# Start the server
uvicorn server.main:app --reload
```

Open `http://localhost:8000` to start sorting.

## Project layout

```
server/          FastAPI app, DB layer, card/pricing sources
frontend/        index.html (sorter UI), dashboard.html
scripts/         Scryfall data download helper
data/            SQLite DB and Scryfall cache (gitignored)
test/            Misc test fixtures and parse scripts
requirements.txt
```

## Known gaps / TODO

- Multi-game support (non-MTG) is scaffolded but untested
- No authentication — intended for local use only
- Scryfall cache must be refreshed manually via `download_scryfall.py`
- CK pricing scraper may break if their site structure changes
