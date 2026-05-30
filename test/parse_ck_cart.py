#!/usr/bin/env python3
"""Parse a saved Card Kingdom sell cart HTML page and produce a sell list CSV
in the same format as the dashboard export: Title, Edition, Foil, Qty."""

import csv
import re
import sys
from pathlib import Path

HTML_FILE = Path(__file__).parent / "Card Kingdom - Magic_ the Gathering, MTG, Magic Cards, Singles, EDH, Decks and Supplies.html"
OUT_FILE = Path(__file__).parent / "ck_sell_cart.csv"

content = HTML_FILE.read_text(encoding="utf-8")

# Split on cart-item-wrapper to get each line item
parts = re.split(r'<div class="row cart-item-wrapper">', content)
items = parts[1:]  # first part is the page header

rows = []
for item in items:
    title_m = re.search(r'<span class="title">(.*?)</span>', item, re.DOTALL)
    edition_m = re.search(r'<span class="edition">(.*?)</span>', item, re.DOTALL)
    qty_m = re.search(r'aria-label="Select quantity, current: (\d+)"', item)

    if not title_m or not edition_m or not qty_m:
        continue

    # Title may span multiple lines when a variant/collector-number suffix is present
    # e.g. "Forest\n                (0276)\n     " → "Forest (0276)"
    title_lines = [l.strip() for l in title_m.group(1).splitlines() if l.strip()]
    title = " ".join(title_lines)
    # Edition text: "Aetherdrift Foil\n                        (C)" — strip condition code
    edition_raw = edition_m.group(1).strip()
    edition = re.sub(r'\s*\([A-Z]\)\s*$', '', edition_raw).strip()
    foil = "true" if re.search(r'<div class="foil">', item) else "false"
    qty = int(qty_m.group(1))

    rows.append([title, edition, foil, qty])

with OUT_FILE.open("w", newline="", encoding="utf-8") as f:
    writer = csv.writer(f)
    writer.writerow(["Title", "Edition", "Foil", "Qty"])
    writer.writerows(rows)

print(f"Wrote {len(rows)} rows to {OUT_FILE}")
