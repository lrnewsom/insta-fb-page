# Roadmap

Rough sequencing from here to a live page. Phases 1 and 2 are independent — start the
credential paperwork first because it has the longest lead time, then spend the waiting on
content, which is where the real hours are.

## Phase 0 — Fix the poster (blocking)

The backend review found the state machine has no guarded transitions and no durability
across restart. Two of these silently lose or duplicate posts, which is the one class of
failure this design says is unacceptable. **Nothing goes live until these land.**

Tracked as tickets in `.scratch/poster-state-machine/issues/`. All six are done.

1. ~~`add_error_handler`~~ — `on_error` in `bot.py`, truncated to Telegram's message limit
   so the alert survives a long traceback. Ticket 01.
2. ~~A guarded `transition(conn, id, from, to)`~~ — the expected status rides in the UPDATE's
   WHERE clause, so check and write are one statement. `set_status` is gone; every caller and
   every test routes through the guard. Closes double-publish and
   late-approval-breaks-parity at the root. Ticket 02.
3. ~~`due_at` column + re-arm approved posts on startup~~ — the slot is written by the same
   statement as the approval, and `rearm` rebuilds the publish jobs as `post_init`. A post
   already overdue at boot is re-asked, not auto-published. Ticket 03.
4. ~~`publishing` / `failed` statuses, and catch `Exception` broadly in `publish_job`~~ —
   every failure is terminal and never retried, because a `media_publish` timeout more likely
   means Meta published and lost the response than that nothing happened. `rearm` also sweeps
   posts left mid-publish by a crash. Folds in the old item 5 (`asyncio.to_thread` around
   `pub.publish`, so a slow Meta doesn't stall the bot). Ticket 04.
6. ~~Refuse to start on a freshly-created `queue.db` without `--init`~~ — `require_db`, which
   also treats a 0-byte file as missing. First run on the VM is `bot.py --init`. Ticket 05.

**Phase 0 is complete** — 16 tests in the queue suite, up from 5. What it bought: no
double-publish, no late approval breaking parity, no post lost to a restart, no silent
failure, no automatic republish, and no whole-quarter repost after a disk loss.

None of the `bot.py` changes are runtime-verified — `python-telegram-bot` is not installed on
the laptop, so they are syntax-checked only. The queue logic underneath them is tested; the
handler wiring is not. Exercise it on the VM, or after `pip install -r requirements.txt`,
before Phase 3 — approving a post and restarting inside the window is the check that matters.

~~Also fold in: `sync_content` must skip posts with no rendered slides.~~ Already implemented
at `poster/postqueue.py` — the review's finding had been applied before this roadmap was
written.

Deferred to after the first real quarter: findings 8–15 (misleading "queue empty" message,
`INSERT OR IGNORE` discarding caption edits, swallowed `git pull` errors, per-quarter `seq`
collisions).

## Phase 0b — Carried over from the three agent reviews

Already applied: licence enforcement, the hook-is-not-the-quote guard, corrected notice
wording, ADR-0003's premise, the seed content's provenance, and the treatment pipeline
(aspect ratio, scan border, normalisation, flat paper).

Still outstanding:

**Design — before the first live post.** Box widths to `[150, y, 780, h]`: type currently runs
to within 10px of the edge, and Instagram's 3:4 grid crop keeps only x 135–945, so a long hook
would silently lose its first and last characters. Hook to `max_size` 116 with `h: 480` — the
text card is ~88% empty at feed scale and loses badly to the landscape tile beside it. Ink-centred
`draw_block` (the block drifts ~20px down the carousel, worst on slide 1, the one that must look
deliberate). Split slide 5 into author / work / handle at fixed sizes, so the signature card stops
resizing itself post to post. Add `EBGaramond-Italic.ttf` for book titles. Composite the mark on
slide 5 only — on every slide it reads as a watermark, which is repost-account grammar. Fix
`logo.svg`'s `translate(-8, 21)` to `translate(0, 21)`: it centres the ripple bounding box rather
than the cross's axis, putting the stroke 3.6% left of centre in a circular avatar crop.

**Legal — ordered by real risk to the account.**
1. **USPTO clearance search on "Still Waters"** — the only time-sensitive item in any of the
   three reviews. Meta's trademark channel is separate from its copyright channel and can seize
   a handle outright. Renaming at 50 followers is free; at 50,000 it is fatal. Do it before the
   handle accumulates anything.
2. **Email EPM for permission to quote Randy Alcorn.** One email converts the largest
   living-author exposure into a documented licence. Highest return on effort in the audit.
3. Rewrite the 1–3 sentence rule as a **house ceiling, not a safe harbour.** There is no de
   minimis threshold in US copyright, and selecting the most quotable line in a book is the
   qualitative aggravator, not a mitigation. Require original commentary to exceed the quote in
   length for in-copyright authors.
4. Add an **Instagram ToS section and a four-line takedown runbook.** Two omissions the
   document's own thesis demands: posting warrants you hold rights you can sub-license to Meta,
   which is a separate basis for action from DMCA with no counter-notice process at all; and a
   valid §512(g) counter-notice requires your real name and address, so a wrongful takedown
   against a *faceless* page is effectively unappealable without deanonymising. Price that in
   before relying on "we can just counter-notice".
5. `background_source` field on each entry, and a no-identifiable-faces rule for backgrounds —
   publicity rights are a claim from the depicted person, which no copyright control touches.

**Code — from the backend review, unchanged.** See Phase 0.

## Phase 1 — Credentials (blocking, human-only, start now)

```bash
./scripts/setup.sh
```

Ten stages. The long pole is Meta granting `instagram_content_publish` — everything else is
minutes. Start this before the content work so the review runs in the background.

Agent: **DevOps Automator** for the systemd unit, the `EnvironmentFile` wiring, and a nightly
`sqlite3 queue.db .dump` backup.

## Phase 2 — First quarter of content (the actual work)

1. ~~Settle the seed quotes.~~ Done — verified against the CCEL/Goold Owen and the Yale WJE
   Edwards. Both locators held; the Owen `text`, its `verified_by`, and two overclaimed dates
   did not. Note for future quarters: the Historian could not reach EEBO or archive.org, so
   "verified" here means a digital transcription of a named print edition, not a physical
   collation.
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
