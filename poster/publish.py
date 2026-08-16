"""Publish a 5-slide carousel to Instagram via Meta's Graph API.

Meta does NOT accept a file upload for images — you hand it a public `image_url` and
Meta's servers fetch it. That is why the PNGs live on GitHub Pages. It is also why we
never use a reverse-engineered client (instagrapi) or a third-party posting middleman:
the account is the entire asset, and both are ban vectors.

Facebook needs no code here — native crossposting mirrors the post to the Page.
"""
from __future__ import annotations

import argparse
import os
import time
from pathlib import Path

import requests

GRAPH = "https://graph.facebook.com/v21.0"
ROOT = Path(__file__).resolve().parent.parent


class PublishError(RuntimeError):
    """Meta rejected a step. Never swallow this — a silent failure is a missed post."""


def _post(path: str, token: str, **params) -> dict:
    resp = requests.post(f"{GRAPH}/{path}", data={**params, "access_token": token}, timeout=60)
    body = resp.json()
    if "error" in body:
        raise PublishError(f"{path}: {body['error'].get('message', body['error'])}")
    resp.raise_for_status()
    return body


def slide_urls(post_id: str, base_url: str, count: int = 5) -> list[str]:
    return [f"{base_url.rstrip('/')}/out/{post_id}-{i}.png" for i in range(1, count + 1)]


def check_urls(urls: list[str]) -> None:
    """Meta fetches these. A 404 here is a silent publish failure, so fail loudly first."""
    for url in urls:
        resp = requests.head(url, allow_redirects=True, timeout=30)
        if resp.status_code != 200:
            raise PublishError(f"{url} returned {resp.status_code} — Meta will not be able to fetch it")


def publish(post_id: str, caption: str, ig_user_id: str, token: str, base_url: str) -> str:
    urls = slide_urls(post_id, base_url)
    check_urls(urls)

    children = [
        _post(f"{ig_user_id}/media", token, image_url=url, is_carousel_item="true")["id"]
        for url in urls
    ]
    container = _post(
        f"{ig_user_id}/media",
        token,
        media_type="CAROUSEL",
        children=",".join(children),
        caption=caption,
    )["id"]

    # ponytail: fixed short wait instead of polling status_code. Image containers are
    # near-instant; add a real poll if FINISHED ever races us at publish time.
    time.sleep(5)
    return _post(f"{ig_user_id}/media_publish", token, creation_id=container)["id"]


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("post_id")
    ap.add_argument("--caption", default="")
    ap.add_argument("--dry-run", action="store_true", help="print the payloads, call nothing")
    args = ap.parse_args()

    base_url = os.environ.get("PAGES_BASE_URL", "https://<user>.github.io/<repo>")
    urls = slide_urls(args.post_id, base_url)

    if args.dry_run:
        print(f"POST {GRAPH}/<ig-user-id>/media   x{len(urls)}  (is_carousel_item=true)")
        for url in urls:
            print(f"  image_url={url}")
        print(f"POST {GRAPH}/<ig-user-id>/media   media_type=CAROUSEL children=<5 ids>")
        print(f"  caption={args.caption[:70]!r}...")
        print(f"POST {GRAPH}/<ig-user-id>/media_publish  creation_id=<container>")
        return 0

    try:
        ig_user_id, token = os.environ["IG_USER_ID"], os.environ["IG_ACCESS_TOKEN"]
    except KeyError as exc:
        raise SystemExit(f"missing env var {exc}. See README.md") from exc

    print(f"published {publish(args.post_id, args.caption, ig_user_id, token, base_url)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
