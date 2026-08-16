# Deferred decisions

Things deliberately parked, with the trigger for revisiting them.

## The 5-slide structure is provisional

Current: hook / quote / scripture / application / attribution+CTA.

It is a reasonable opening guess, not a researched one. **Revisit after the first quarter's
engagement data** — specifically, check Instagram Insights for where people stop swiping. If
most drop after slide 2, the middle slides are not earning their place and this should
probably become a 3-slide format.

## Reels

Reportedly out-reach static grid posts by 3–5×. Out of scope for v1 because the whole
pipeline is built around still carousels and the approval loop assumes images. Worth testing
once the page has a content bank worth repurposing — a quote card with slow pan and
ambient audio is close to free once the PNG exists.

## Hashtags and CTA

Currently unspecified. Default to a small fixed set appended in the caption, and tune from
Insights rather than guessing up front. Not worth optimising before there is data.

## Facebook-specific captions

Native crossposting mirrors the Instagram caption exactly. Facebook allows clickable links
and Instagram does not, so a Facebook-tailored caption is strictly better — and identical
captions across both can suppress reach. Deferred because it means a second Graph API
integration for a channel that is currently a mirror, not an audience. Revisit if Facebook
starts producing real engagement.

## How quarters actually cycle

Three options still open, and the right answer probably comes from doing one quarter first:

1. Produce a quarter, post it, then **reuse** the same bank next quarter.
2. Build **two distinct banks** and alternate between them quarter by quarter.
3. Just follow **whatever you are reading at the time** — least systematic, most sustainable,
   and closest to the original instinct of a page for your favourite quotes.

## Background library sourcing

Currently procedural only (`treat.py --paper --gradient`). The Met Open Access API
(`studio/fetch_met.py`) is the intended second pillar — 406k CC0 images, and Hudson River
School / luminist landscapes suit the Still Waters identity closely. Everything must still go
through `treat.py`'s duotone so mixed sources read as one brand.

## Avatar export

`assets/logo.svg` is the square-framed mark. No SVG rasteriser is installed locally, so the
one-time PNG export is manual: open it in a browser or Canva, export at 1080×1080, save as
`assets/avatar.png`.
