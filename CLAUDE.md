# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## What this is

"Still Waters" — a faceless Instagram page (mirrored to Facebook by native crossposting)
publishing 5-slide carousels of quotes from great Christians plus a Bible verse, every 2 days.
Python, no framework, ~900 lines total.

Read `CONTEXT.md` first: it is the domain glossary (Quote, Provenance, Slide, Checkerboard,
Parity, Slot…) and this codebase's names track it exactly. `docs/adr/` holds the three
decisions that shape everything else.

## Commands

```bash
pip install -r requirements.txt
set -a; source .env; set +a       # nothing auto-loads .env — no python-dotenv here

./scripts/setup.sh                # 10-stage credential wizard, resumable, writes .env

# studio (laptop, quarterly)
python3 studio/fetch_met.py --query "landscape river light" --limit 20
python3 studio/treat.py --treat assets/backgrounds/_raw/*.jpg
python3 studio/treat.py --paper 5 --gradient 5
python3 studio/render.py --quarter 2026-q4 [--post 2026q4-001]

# poster (VM, always on)
python3 poster/bot.py
python3 poster/publish.py 2026q4-001 --dry-run    # no credentials needed

# tests — plain asserts, no framework needed
python3 studio/test_render.py
python3 poster/test_postqueue.py
pytest studio/test_render.py::test_long_quote_shrinks_to_fit   # single test
```

Tests import `render` / `postqueue` as top-level modules, so they only work when run from
their own directory or by path as above.

## Architecture

The split is the central decision (ADR-0001) and the thing most likely to be violated by a
well-meaning change:

- **`studio/`** creates. Laptop only, ~4× a year, human in the loop. Pillow, network calls,
  file writes.
- **`poster/`** publishes. Free GCP `e2-micro`, always on, and *deliberately incapable of
  creating anything* — it renders nothing, writes no content, calls no model. Do not add
  rendering, generation or content edits here.

They share a git repo and nothing else. Content flows one way: laptop → commit → `git pull`
on the VM.

```
content/*.yaml --render.py--> out/*.png --git push--> GitHub Pages
git pull --> sqlite queue --> Telegram ask --approve--> Graph API --> Instagram --> Facebook
```

`licence.py` sits at the repo root, imports nothing, and is imported by *both* halves — the
poster must be able to check a caption without installing Pillow.

### Things that are load-bearing

**Provenance is enforced, not advised.** `render.py:validate` refuses to draw a card missing
`quote.{text,author,work,locator,verified_by}` or `scripture.{ref,text,translation}`, and
rejects a `hook` that is the quote with the punctuation changed. `verified_by` means someone
opened the actual text; a model asserting a citation is not verification. This is the quality
moat — never relax it to get a batch out.

**Licensing is enforced twice.** `licence.check` runs at render time *and* at
`sync_content` enqueue time, because captions are read straight from YAML by the poster, so a
caption edited after rendering would otherwise ship without its required notice. Allow-list
lives in `licence.py`; the prose is `docs/LEGAL.md`; keep them in step. Notice strings are
verbatim from the publishers — do not paraphrase. ESV and NIV are off-limits (ADR-0003).

**Parity.** `postqueue.next_post` never returns the same `card_type` twice running, and
follows `posted_ord` (what actually published) rather than `seq` (content order), because a
rejection pulls the next post *of the same type*. Break the checkerboard once and the grid
reads as random forever.

**Meta fetches `image_url`; it does not accept uploads.** That is why `out/` is committed and
not gitignored, why GitHub Pages exists in this design, and why `check_urls` HEADs every slide
before publishing — a 404 is a silent publish failure. Never swap in a reverse-engineered
client (instagrapi) or a posting middleman; both are ban vectors and the account is the whole
asset (ADR-0002).

**Approval semantics.** Approve → publish at the slot 24h later. Reject → skip the slot,
advance to the next post of the same type. No response → skip the slot, re-ask the same post.
Nothing ever posts unreviewed; a slipped slot is a non-event.

**One treatment for every background.** `treat.py:treat` (autocontrast → duotone → darken →
blur, with `ImageOps.fit` not `resize`) is what makes a museum painting, a stock photo and a
procedural gradient read as one brand. Its docstring explains why each step is there before
you tune it.

## Current state

`docs/ROADMAP.md` Phase 0 lists poster state-machine fixes that are **blocking first live
post** (guarded transitions, durable `due_at` re-arm on restart, error handler). `docs/CIRCLE-BACK.md`
holds deliberately deferred decisions and the trigger for revisiting each.

Before the first live post, run the whole flow against a throwaway Instagram Professional
account.

## Agent skills

### Issue tracker

Issues and specs live as markdown under `.scratch/<feature>/` in this repo — there is no
remote issue tracker. See `docs/agents/issue-tracker.md`.

### Triage labels

The five canonical roles, unchanged (`needs-triage`, `needs-info`, `ready-for-agent`,
`ready-for-human`, `wontfix`). See `docs/agents/triage-labels.md`.

### Domain docs

Single-context: `CONTEXT.md` and `docs/adr/` at the repo root. See `docs/agents/domain.md`.
