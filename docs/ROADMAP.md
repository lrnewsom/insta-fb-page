# Roadmap

Rough sequencing from here to a live page. Phases 1 and 2 are independent — start the
credential paperwork first because it has the longest lead time, then spend the waiting on
content, which is where the real hours are.

## Phase 0 — Fix the poster (blocking)

The backend review found the state machine has no guarded transitions and no durability
across restart. Two of these silently lose or duplicate posts, which is the one class of
failure this design says is unacceptable. **Nothing goes live until these land.**

1. `add_error_handler` — 4 lines, and it makes every other silent failure visible. Do this first.
2. A guarded `transition(conn, id, from, to)` that all callers route through, checking
   `rowcount`. Closes double-publish and late-approval-breaks-parity at the root.
3. `due_at` column + re-arm approved posts on startup. Closes the silent-loss window.
4. `publishing` / `failed` statuses, and catch `Exception` broadly in `publish_job`. A timeout
   on `media_publish` probably means Meta *did* publish — never auto-retry that.
5. `asyncio.to_thread` around `pub.publish` so a slow Meta doesn't stall the bot. One line.
6. Refuse to start on a freshly-created `queue.db` without `--init`. Turns "lost the disk, whole
   quarter republishes" into a slipped slot.

Also fold in: `sync_content` must skip posts with no rendered slides (a post the renderer
skipped for bad provenance currently still enters the queue and blocks its card type forever).

Deferred to after the first real quarter: findings 8–15 (misleading "queue empty" message,
`INSERT OR IGNORE` discarding caption edits, swallowed `git pull` errors, per-quarter `seq`
collisions).

## Phase 1 — Credentials (blocking, human-only, start now)

```bash
./scripts/setup.sh
```

Ten stages. The long pole is Meta granting `instagram_content_publish` — everything else is
minutes. Start this before the content work so the review runs in the background.

Agent: **DevOps Automator** for the systemd unit, the `EnvironmentFile` wiring, and a nightly
`sqlite3 queue.db .dump` backup.

## Phase 2 — First quarter of content (the actual work)

1. **Settle the seed quotes.** Two entries are in `content/2026-q4.yaml` unverified against a
   real edition. Agent: **Historian**.
2. **Pick the quarter's theme.** Currently "Mortification & the shortness of life". A theme is
   what makes research tractable and the page coherent — don't skip it.
3. **Build the background library.** `fetch_met.py` for CC0 paintings, `treat.py --paper
   --gradient` for procedural, everything through the same duotone. Agent: **Image Prompt
   Engineer**.
4. **Produce ~45 posts** — roughly 23 text, 22 landscape. The counts must stay balanced or the
   checkerboard runs out of one type and the page stops early. Agent: **Content Creator** for
   hooks, applications and captions only — never quote text.
5. **Compliance pass** before rendering. Agent: **Legal Compliance Checker**.
6. **Visual pass** on the rendered batch. Agent: **Brand Guardian**.

## Phase 3 — Dry run

Point the env vars at a **throwaway** Instagram Professional account and run the whole loop:
render → push → Pages serves → Telegram asks → approve → publishes → Facebook mirrors.

Verify specifically that GitHub Pages returns 200 on a real slide. Meta fetches those URLs
rather than accepting an upload, so a 404 there is a silent publish failure.

## Phase 4 — Launch

- Export `assets/logo.svg` to a 1080×1080 avatar (manual — no SVG rasteriser installed).
- Write the bio. It is the only place a link can live.
- Repoint env vars at the real account, start the bot under systemd.

## Phase 5 — After the first quarter

- **Revisit the 5-slide structure.** It is a guess, not a finding. Check Insights for where
  people stop swiping; if most drop after slide 2, cut to 3 slides. Agent: **Analytics Reporter**.
- **Grid and cadence review.** Agent: **Instagram Curator**.
- **Decide how quarters cycle** — reuse, two alternating banks, or just follow what you are
  reading. See `docs/CIRCLE-BACK.md`.
- **Consider Reels.** Reportedly 3–5× the reach of grid posts, and nearly free once the PNGs exist.

## Long poles, honestly

- Meta's permission review — out of our hands, start it today.
- Producing 45 verified quotes — this is the real cost of the project, and it is not automatable
  without giving up the thing that makes the page trustworthy.
