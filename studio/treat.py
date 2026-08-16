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
    base = Image.new("RGB", SIZE, PAPER)
    grain = Image.effect_noise(SIZE, 12).convert("RGB")
    return Image.blend(base, grain, 0.06)


def gradient(seed: int = 0) -> Image.Image:
    """Navy-to-aqua ramp. Procedural, on-brand, and free of any sourcing question."""
    ramp = Image.linear_gradient("L").resize(SIZE)
    if seed % 2:
        ramp = ramp.rotate(180)
    return ImageOps.colorize(ramp, black=DEEP, white=AQUA)


def treat(img: Image.Image, darken: float = 0.55, blur: float = 3.0) -> Image.Image:
    """Desaturate -> duotone into the Still Waters ramp -> darken -> blur.

    Darken and blur exist so light type holds contrast over a busy painting. Turning
    them down is how a background stops being a background.
    """
    gray = ImageOps.grayscale(img.convert("RGB").resize(SIZE))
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
