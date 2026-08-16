"""Render a post's 5 carousel slides from content YAML + a template.

Runs on the laptop during a quarterly studio session. Never on the server.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import yaml
from PIL import Image, ImageDraw, ImageFont, ImageOps

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
import licence  # noqa: E402  — repo-root module, shared with the poster
FONTS = ROOT / "assets" / "fonts"
TEMPLATES = ROOT / "assets" / "templates"
BACKGROUNDS = ROOT / "assets" / "backgrounds"
CONTENT = ROOT / "content"
OUT = ROOT / "out"

SLIDES = ("hook", "quote", "scripture", "application", "attribution")
REQUIRED_QUOTE = ("text", "author", "work", "locator", "verified_by")
REQUIRED_SCRIPTURE = ("ref", "text", "translation")
REQUIRED_TOP = ("id", "card_type", "hook", "application", "background", "caption")


class ProvenanceError(ValueError):
    """A card was missing the sourcing that makes it safe to publish."""


class FitError(ValueError):
    """Text will not fit its declared box even at the minimum font size."""


def validate(entry: dict) -> dict:
    """No card gets drawn without full provenance. This is the whole quality moat.

    `verified_by` means "I found this in the actual text" — not "a model said so".
    A quote traceable only to a quote-aggregator site does not belong here.
    """
    missing = [k for k in REQUIRED_TOP if not entry.get(k)]
    missing += [f"quote.{k}" for k in REQUIRED_QUOTE if not (entry.get("quote") or {}).get(k)]
    missing += [
        f"scripture.{k}" for k in REQUIRED_SCRIPTURE if not (entry.get("scripture") or {}).get(k)
    ]
    if missing:
        raise ProvenanceError(f"{entry.get('id', '<no id>')}: missing {', '.join(missing)}")

    # A hook that is just the quote re-punctuated is a reworded quote wearing the
    # costume of written copy — the one thing this page promises never to do.
    flat = lambda s: "".join(c for c in s.lower() if c.isalnum())
    if flat(entry["hook"]) == flat(entry["quote"]["text"]):
        raise ProvenanceError(
            f"{entry['id']}: hook is the quote verbatim — write a hook, don't re-punctuate"
        )

    licence.check(entry)
    return entry


def load_font(spec: dict, size: int) -> ImageFont.FreeTypeFont:
    font = ImageFont.truetype(str(FONTS / f"{spec['font']}.ttf"), size)
    try:
        font.set_variation_by_name(spec.get("weight", "Regular"))
    except (OSError, AttributeError):
        pass  # static font or missing named instance; the default instance is fine
    return font


def wrap(text: str, font: ImageFont.FreeTypeFont, max_w: float) -> list[str]:
    """Pixel-aware greedy wrap. Explicit newlines are preserved as hard breaks."""
    lines: list[str] = []
    for para in text.split("\n"):
        line = ""
        for word in para.split():
            trial = f"{line} {word}".strip()
            if not line or font.getlength(trial) <= max_w:
                line = trial
            else:
                lines.append(line)
                line = word
        lines.append(line)
    return lines


def fit(text: str, spec: dict) -> tuple[ImageFont.FreeTypeFont, list[str], int]:
    """Shrink the font until the wrapped text fits its box.

    Quote length varies enormously — Owen writes long, Spurgeon writes short — so
    a fixed size either overflows the canvas or leaves short quotes looking lost.
    """
    _, _, w, h = spec["box"]
    for size in range(spec["max_size"], spec["min_size"] - 1, -2):
        font = load_font(spec, size)
        lines = wrap(text, font, w)
        leading = int(size * spec.get("leading", 1.3))
        widest = max((font.getlength(ln) for ln in lines), default=0)
        if widest <= w and len(lines) * leading <= h:
            return font, lines, leading
    raise FitError(
        f"{text[:50]!r} does not fit {w}x{h} at {spec['min_size']}px — shorten it or widen the box"
    )


def draw_block(img: Image.Image, text: str, spec: dict) -> Image.Image:
    x, y, w, h = spec["box"]
    font, lines, leading = fit(text, spec)
    draw = ImageDraw.Draw(img)
    top = y + (h - len(lines) * leading) // 2  # vertically centred within the box
    align = spec.get("align", "center")
    for i, line in enumerate(lines):
        lw = font.getlength(line)
        lx = {"center": x + (w - lw) / 2, "left": x, "right": x + w - lw}[align]
        draw.text((lx, top + i * leading), line, font=font, fill=spec["color"])
    return img


def slide_text(entry: dict, name: str) -> str:
    q, s = entry["quote"], entry["scripture"]
    return {
        "hook": entry["hook"],
        "quote": f"“{q['text']}”",
        "scripture": f"{s['text']}\n\n— {s['ref']} ({s['translation']})",
        "application": entry["application"],
        "attribution": f"{q['author']}\n{q['work']}\n{q['locator']}\n\n@stillwaters",
    }[name]


def render_post(entry: dict, outdir: Path = OUT) -> list[Path]:
    validate(entry)
    tpl = json.loads((TEMPLATES / f"{entry['card_type']}.json").read_text())
    # treat.py has already fitted backgrounds to SIZE without distortion. Re-resizing
    # here would squash any that is not square, so only pad/centre-crop if needed.
    bg = ImageOps.fit(
        Image.open(BACKGROUNDS / entry["background"]).convert("RGB"),
        tuple(tpl["size"]), Image.LANCZOS,
    )
    outdir.mkdir(parents=True, exist_ok=True)
    paths = []
    for i, name in enumerate(SLIDES, start=1):
        img = draw_block(bg.copy(), slide_text(entry, name), tpl["slides"][name])
        path = outdir / f"{entry['id']}-{i}.png"
        img.save(path)
        paths.append(path)
    return paths


def load_quarter(path: Path) -> list[dict]:
    return yaml.safe_load(path.read_text()) or []


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--quarter", default="2026-q4", help="content/<quarter>.yaml")
    ap.add_argument("--post", help="render only this post id")
    ap.add_argument("--out", type=Path, default=OUT)
    args = ap.parse_args()

    entries = load_quarter(CONTENT / f"{args.quarter}.yaml")
    if args.post:
        entries = [e for e in entries if e.get("id") == args.post]
        if not entries:
            print(f"no post {args.post!r} in {args.quarter}", file=sys.stderr)
            return 1

    failed = 0
    for entry in entries:
        try:
            paths = render_post(entry, args.out)
        except (ProvenanceError, FitError, licence.LicenceError) as exc:
            print(f"SKIP {exc}", file=sys.stderr)
            failed += 1
            continue
        print(f"{entry['id']} [{entry['card_type']}] -> {len(paths)} slides")
    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main())
