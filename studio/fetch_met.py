"""Pull CC0 candidate backgrounds from The Met's Open Access collection.

406k public-domain images, free JSON API, no key. Hudson River School and luminist
landscapes suit the Still Waters identity closely. Everything fetched here still has to
go through `treat.py` before it is usable as a background.
"""
from __future__ import annotations

import argparse
from pathlib import Path

import requests

API = "https://collectionapi.metmuseum.org/public/collection/v1"
ROOT = Path(__file__).resolve().parent.parent
RAW = ROOT / "assets" / "backgrounds" / "_raw"


def search(query: str, limit: int) -> list[int]:
    resp = requests.get(
        f"{API}/search", params={"q": query, "hasImages": "true", "medium": "Paintings"}, timeout=60
    )
    resp.raise_for_status()
    return (resp.json().get("objectIDs") or [])[: limit * 4]  # over-fetch; many lack an image


def fetch(object_id: int) -> tuple[str, str] | None:
    """Return (title, image_url) only for genuinely public-domain objects."""
    obj = requests.get(f"{API}/objects/{object_id}", timeout=60).json()
    if not obj.get("isPublicDomain") or not obj.get("primaryImage"):
        return None
    return obj.get("title", str(object_id)), obj["primaryImage"]


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--query", default="landscape river light")
    ap.add_argument("--limit", type=int, default=10)
    args = ap.parse_args()

    RAW.mkdir(parents=True, exist_ok=True)
    saved = 0
    for object_id in search(args.query, args.limit):
        if saved >= args.limit:
            break
        found = fetch(object_id)
        if not found:
            continue
        title, url = found
        out = RAW / f"met-{object_id}.jpg"
        out.write_bytes(requests.get(url, timeout=120).content)
        print(f"{out.name}  {title[:60]}")
        saved += 1

    print(f"\n{saved} images in {RAW}")
    print(f"now: python3 studio/treat.py --treat {RAW}/*.jpg")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
