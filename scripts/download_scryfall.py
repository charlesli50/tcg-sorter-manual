#!/usr/bin/env python3
"""Download Scryfall default-cards bulk data to data/scryfall_bulk.json."""

import json
import sys
import urllib.request
from pathlib import Path

BULK_LIST_URL = "https://api.scryfall.com/bulk-data"
DATA_DIR = Path(__file__).parent.parent / "data"
HEADERS = {"User-Agent": "tcg-sorter-manual/1.0", "Accept": "application/json"}


def _open(url: str):
    req = urllib.request.Request(url, headers=HEADERS)
    return urllib.request.urlopen(req)


def main():
    DATA_DIR.mkdir(exist_ok=True)
    out_path = DATA_DIR / "scryfall_bulk.json"

    print("Fetching bulk data index from Scryfall...")
    with _open(BULK_LIST_URL) as resp:
        bulk_index = json.loads(resp.read())

    download_url = None
    for entry in bulk_index.get("data", []):
        if entry["type"] == "default_cards":
            download_url = entry["download_uri"]
            size_mb = entry.get("size", 0) / 1_000_000
            print(f"Found default-cards bulk file ({size_mb:.0f} MB)")
            break

    if not download_url:
        print("ERROR: Could not find default_cards entry in bulk data index.")
        sys.exit(1)

    print(f"Downloading to {out_path} ...")

    def progress(count, block_size, total_size):
        if total_size > 0:
            pct = min(count * block_size / total_size * 100, 100)
            mb = count * block_size / 1_000_000
            total_mb = total_size / 1_000_000
            print(f"\r  {mb:.1f} / {total_mb:.1f} MB ({pct:.0f}%)", end="", flush=True)

    opener = urllib.request.build_opener()
    opener.addheaders = list(HEADERS.items())
    urllib.request.install_opener(opener)
    urllib.request.urlretrieve(download_url, out_path, reporthook=progress)
    print(f"\nDone. Saved to {out_path}")


if __name__ == "__main__":
    main()
