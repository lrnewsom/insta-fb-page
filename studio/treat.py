"""Background factory + the one treatment that makes mixed sources look like one brand.

Met paintings, Unsplash photos and Canva exports arrive looking nothing alike. Forcing
every one of them through the same duotone/darken/blur is the highest-leverage thing
available for visual coherence — far more than the choice of source.
"""
from __future__ import annotations

import argparse
from pathlib import Path

from PIL import Image, ImageEnhance, ImageFilter, ImageOps

ROOT = Path(__file__).resolve().parent.parent
BACKGROUNDS = ROOT / "assets" / "backgrounds"
SIZE = (1080, 1080)

# Still Waters palette — keep in sync with assets/templates/*.json
NAVY = "#04395E"
DEEP = "#0B2942"
AQUA = "#9AD1D4"
PAPER = "#F8FCFC"


def paper(seed: int = 0) -> Image.Image:
    """Off-white card stock. Text-card backgrounds: nothing competes with the type."""
    # Flat, deliberately. The old 6% noise blend measured under one 8-bit level —
    # invisible as texture, but it pushed each card to ~740KB and sub-level noise over
    # a large flat field is what JPEG encoders turn into visible blotching. It also
    # shifted the card off #F8FCFC, drifting from the Still Waters site's own white.
    return Image.new("RGB", SIZE, PAPER)


def gradient(seed: int = 0) -> Image.Image:
    """Navy-to-aqua ramp. Procedural, on-brand, and free of any sourcing question."""
    ramp = Image.linear_gradient("L").resize(SIZE)
    if seed % 2:
        ramp = ramp.rotate(180)
    return ImageOps.colorize(ramp, black=DEEP, white=AQUA)


def treat(img: Image.Image, darken: float = 0.58, blur: float = 3.0) -> Image.Image:
    """Normalise -> duotone into the Still Waters ramp -> darken -> blur.

    Darken and blur exist so light type holds contrast over a busy painting. Turning
    them down is how a background stops being a background.

    `autocontrast` is the load-bearing step and the easy one to omit: without it a dark
    nocturne never reaches the aqua end of the ramp, so it lands in a different
    luminance band from a bright photograph — the opposite of the coherence this
    function exists to create. It is also why darken can sit at 0.58 rather than 0.55
    and still leave the painting visible.

    `fit` rather than `resize`: a plain resize squashes any non-square source, and a
    distorted painting is the most obvious "made in a hurry" tell there is. The small
    crop first removes museum scan margins, which the blur would otherwise smear into
    a dark frame around every slide.
    """
    img = img.convert("RGB")
    img = ImageOps.crop(img, int(min(img.size) * 0.02))
    img = ImageOps.fit(img, SIZE, Image.LANCZOS, centering=(0.5, 0.42))
    gray = ImageOps.autocontrast(ImageOps.grayscale(img), cutoff=2)
    duo = ImageOps.colorize(gray, black=DEEP, white=AQUA)
    duo = ImageEnhance.Brightness(duo).enhance(darken)
    return duo.filter(ImageFilter.GaussianBlur(blur))


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--paper", type=int, default=0, metavar="N", help="generate N paper cards")
    ap.add_argument("--gradient", type=int, default=0, metavar="N", help="generate N gradients")
    ap.add_argument("--treat", nargs="*", type=Path, default=[], help="source images to treat")
    ap.add_argument("--darken", type=float, default=0.55)
    ap.add_argument("--blur", type=float, default=3.0)
    args = ap.parse_args()

    BACKGROUNDS.mkdir(parents=True, exist_ok=True)
    for i in range(args.paper):
        paper(i).save(BACKGROUNDS / f"paper-{i:02d}.png")
    for i in range(args.gradient):
        gradient(i).save(BACKGROUNDS / f"gradient-{i:02d}.png")
    for src in args.treat:
        out = BACKGROUNDS / f"treated-{src.stem}.png"
        treat(Image.open(src), args.darken, args.blur).save(out)
        print(out.name)

    if not (args.paper or args.gradient or args.treat):
        ap.error("nothing to do — pass --paper, --gradient or --treat")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
