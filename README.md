# Still Waters — Instagram/Facebook quote page

A faceless page posting swipeable carousels of quotes from great Christians and Bible verses,
every 2 days. Same name, mark and palette as the Still Waters project, so the audience earned
here is a warm start for the site later.

Two halves that share this repo and nothing else:

- **studio/** — runs on the laptop, ~4× a year. Research, verify, render, commit.
- **poster/** — runs on a free VM, always on. Asks you to approve the next post 24h ahead,
  then publishes it. It renders nothing, writes nothing and calls no model.

```
laptop:  content/*.yaml ──render──> out/*.png ──git push──> GitHub Pages
server:  git pull ──> Telegram ask ──approve──> Graph API ──> Instagram ──> Facebook (native crosspost)
```

## Setup

```bash
pip install -r requirements.txt
```

### Run the setup wizard

```bash
./scripts/setup.sh
```

Ten stages, all of them things only a human can do — clicking through the Meta, Telegram,
GitHub and GCP dashboards. It opens each URL, tells you what to click, and writes every
captured value into `.env`. Stop with Ctrl-C and re-run any time; it keeps what it already saved.

It covers, in order:

1. Instagram → Professional, linked to a Facebook Page
2. Meta Business Suite → enable IG-to-Facebook crossposting *(the entire Facebook integration — there is no Facebook code in this repo)*
3. Create the Meta app → `META_APP_ID`, `META_APP_SECRET`
4. Graph API Explorer → short-lived user token, with `instagram_content_publish`
5. Exchange it for a 60-day long-lived token *(automatic)*
6. Derive the **Page** token and the Instagram user id *(automatic)* → `IG_ACCESS_TOKEN`, `IG_USER_ID`
7. BotFather → `TELEGRAM_BOT_TOKEN`
8. Read your chat id from `getUpdates` *(automatic)* → `TELEGRAM_CHAT_ID`
9. Create the repo, enable Pages, and verify a slide returns 200 → `PAGES_BASE_URL`
10. Create the always-free GCP `e2-micro`

Stage 6 is the one that matters operationally. A Page access token derived from a long-lived
user token reports `expires_at: 0` and **does not expire**. Stopping at the 60-day user token
would mean re-running this every two months to keep the poster alive.

Stage 9 verifies Pages actually serves a slide, because Meta fetches `image_url` rather than
accepting an upload — a 404 there is a silent publish failure.

### Loading the credentials

The wizard writes `.env`, but **nothing loads it automatically** — there is no `python-dotenv`
here. Every command below that touches Meta or Telegram needs the values in the environment:

```bash
set -a; source .env; set +a
```

On the VM, give the systemd unit `EnvironmentFile=/path/to/insta-fb-page/.env` instead.

## Studio workflow (quarterly)

```bash
python3 studio/fetch_met.py --query "landscape river light" --limit 20   # CC0 candidates
python3 studio/treat.py --treat assets/backgrounds/_raw/*.jpg            # one look for all sources
python3 studio/treat.py --paper 5 --gradient 5                          # procedural backgrounds

# write content/<quarter>.yaml, then:
python3 studio/render.py --quarter 2026-q4
git add -A && git commit -m "2026 Q4 batch" && git push
```

Read `docs/LEGAL.md` before adding anything by a living or 20th-century author. The renderer
refuses to draw a card missing provenance — that is deliberate, and it is the main quality moat.

## Poster (on the VM)

```bash
set -a; source .env; set +a
python3 poster/bot.py
```

Approve → publishes 24h later. Reject → skips the slot and moves to the next post *of the same
card type*, so the alternating grid never falls out of parity. No response → skips the slot and
re-asks the same post next cycle. Nothing ever posts unreviewed.

Recommended host: GCP `e2-micro` in `us-central1` (Always Free, 24/7). Run it under systemd.

## Tests

```bash
python3 studio/test_render.py     # provenance enforcement + text autofit/overflow
python3 poster/test_postqueue.py  # checkerboard parity across rejections and skips
python3 poster/publish.py 2026q4-001 --dry-run   # prints Graph API payloads, calls nothing
#   (the dry run needs no credentials; a real publish needs `source .env` first)
```

Before the first live post, run the whole flow against a **throwaway** Instagram Professional
account. Only then point the env vars at the real one.

## Layout

| Path | |
|---|---|
| `content/*.yaml` | Quotes, captions, provenance — the reviewable source of truth |
| `assets/templates/*.json` | Text box coordinates per card type |
| `assets/backgrounds/` | Treated backgrounds, ready to use |
| `out/` | Rendered slides. Served by Pages, **not** gitignored |
| `docs/LEGAL.md` | What we may post, and the required copyright notices |
| `docs/CIRCLE-BACK.md` | Deferred decisions and their triggers |
