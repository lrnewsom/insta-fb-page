# What we may post

The realistic risk here is **not** a lawsuit. It is a DMCA takedown → Meta's
repeat-infringer policy → account deletion. For a faceless page the account is the entire
asset, so the cost of a mistake is starting over from zero, not legal fees.

Two distinctions the whole pipeline rests on:

1. **Copyright protects expression, not ideas or facts.** Retelling the story of *Bruchko*
   in our own words is unrestricted. Reproducing its paragraphs is not.
2. **Attribution solves plagiarism, not copyright.** They are separate problems. We need both.

## Source tiers

| Source | Rule |
|---|---|
| Puritans — Owen, Baxter, Bunyan, Edwards — plus Spurgeon, Ryle, Murray (published pre-1931) | Public domain in the US. Unrestricted |
| Bible: **KJV, BSB, ASV, WEB** | Public domain. Unrestricted |
| Bible: **CSB** | Up to 1,000 verses with no written permission, provided they are under 50% of the work and not a complete book. **Notice required where the material appears** |
| Bible: **NASB** | Same 1,000-verse terms (The Lockman Foundation). Notice required |
| Bible: **ESV — do not use** | Non-commercial use only, 500 verses, and Crossway licenses to organizations rather than individuals. The whole archive becomes non-compliant the day the page earns anything |
| Bible: **NIV** | Effectively off-limits. Do not use |
| C.S. Lewis, A.W. Tozer, Randy Alcorn, *God's Smuggler*, *Bruchko*, *The Insanity of God* | In copyright. **1–3 sentences maximum**, always with full attribution. Never more |
| GotQuestions.org | Their terms permit ≤200 words/article and ≤10% of the work, non-commercially, credited to Got Questions Ministries. We use it for **research only** — it is explanatory prose, not quotable material |
| The Met Open Access, Rijksmuseum, Art Institute of Chicago | CC0. Unrestricted |
| Unsplash, Pexels, Pixabay | Free for commercial use, no attribution required |

The C.S. Lewis Company is the most actively protective estate on this list. Treat Lewis as
the tightest of the in-copyright tier.

## Required notice lines

Any caption containing one of these translations must carry its notice:

- **CSB** — `Scripture quotations marked CSB are from the Christian Standard Bible®, Copyright © 2020 by Holman Bible Publishers. Used by permission.`
- **NASB** — `Scripture quotations taken from the (NASB®) New American Standard Bible®, Copyright © 1960–2020 by The Lockman Foundation. Used by permission.`
- **KJV / BSB / ASV / WEB** — public domain; a short `(KJV, public domain)` is courtesy, not obligation.

## Provenance

Separate from copyright, and the more likely way this page dies.

Christian quote culture is saturated with misattribution — "Preach the gospel, use words if
necessary" is not Francis of Assisi, and a large share of what circulates as Spurgeon is not
Spurgeon. A faceless page has no reputation to absorb a public correction.

So: **no quote enters `content/*.yaml` without a locatable primary source** — work title plus
chapter, section, or page. `studio/render.py:validate` refuses to draw a card missing any of
`text`, `author`, `work`, `locator`, `verified_by`.

`verified_by` means *found in the actual text*. A model asserting a citation is not a source —
models fabricate plausible ones fluently, which is exactly why the field exists.
