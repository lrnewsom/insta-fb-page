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

### 1. Meta plumbing — start here, it has the longest lead time

1. Convert the Instagram account to **Professional**, and link it to a **Facebook Page**.
2. In Meta Business Suite, turn on **crossposting** from Instagram to the Page. This is all
   Facebook needs — there is no Facebook code in this repo.
3. Create a Meta developer app and request **`instagram_business_content_publish`**.
4. Get a long-lived access token and note the IG user id.

### 2. GitHub Pages

Enable Pages on this repo. Meta will not accept a file upload — you hand it a public
`image_url` and Meta's servers fetch it, so `out/` has to be reachable over HTTPS.

Verify before the first live post; a 404 here is a silent publish failure.

### 3. Environment

```bash
export PAGES_BASE_URL=https://<user>.github.io/<repo>
export IG_USER_ID=...
export IG_ACCESS_TOKEN=...
export TELEGRAM_BOT_TOKEN=...   # from @BotFather
export TELEGRAM_CHAT_ID=...     # your own chat id
```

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
