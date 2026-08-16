"""The check. Guards the two things that silently ruin a batch: bad provenance and overflow.

Run with `pytest studio/test_render.py`, or just `python3 studio/test_render.py`.
"""
from __future__ import annotations

import copy
import json
import tempfile
from pathlib import Path

from PIL import Image

from render import (
    CONTENT,
    SLIDES,
    TEMPLATES,
    FitError,
    ProvenanceError,
    fit,
    load_quarter,
    render_post,
    validate,
    wrap,
)
import licence  # after render, which puts the repo root on sys.path

ENTRY = load_quarter(CONTENT / "2026-q4.yaml")[0]
SPEC = json.loads((TEMPLATES / "text.json").read_text())["slides"]["quote"]


def test_missing_provenance_raises():
    """A quote with no locator must never reach the canvas."""
    for field in ("locator", "verified_by", "work", "author"):
        broken = copy.deepcopy(ENTRY)
        del broken["quote"][field]
        try:
            validate(broken)
        except ProvenanceError as exc:
            assert f"quote.{field}" in str(exc)
        else:
            raise AssertionError(f"missing quote.{field} rendered anyway")


def test_missing_translation_raises():
    broken = copy.deepcopy(ENTRY)
    del broken["scripture"]["translation"]
    try:
        validate(broken)
    except ProvenanceError as exc:
        assert "scripture.translation" in str(exc)
    else:
        raise AssertionError("a verse with no translation rendered anyway")


def test_long_quote_shrinks_to_fit():
    """Owen writes long, Spurgeon writes short. The long one must shrink, not overflow."""
    short_font, _, _ = fit("Be killing sin.", SPEC)
    long_font, lines, leading = fit(" ".join(["mortification of indwelling sin"] * 12), SPEC)
    assert long_font.size < short_font.size, "long quote did not shrink"

    _, _, w, h = SPEC["box"]
    assert max(long_font.getlength(ln) for ln in lines) <= w, "text wider than its box"
    assert len(lines) * leading <= h, "text taller than its box"


def test_impossible_quote_raises_rather_than_overflowing():
    """Silent overflow off the canvas is the failure mode we cannot see in review."""
    try:
        fit(" ".join(["unfitting"] * 4000), SPEC)
    except FitError:
        pass
    else:
        raise AssertionError("an unrenderable quote was drawn instead of rejected")


def test_wrap_respects_width_and_hard_breaks():
    font, _, _ = fit("short", SPEC)
    lines = wrap("alpha beta gamma delta\nsecond paragraph here", font, 300)
    assert all(font.getlength(ln) <= 300 for ln in lines)
    assert "second paragraph here" in " ".join(lines)


def test_disallowed_translation_is_refused():
    """LEGAL.md bans ESV and NIV. Before licence.py, both rendered without complaint."""
    for bad in ("ESV", "NIV", "MSG"):
        entry = copy.deepcopy(ENTRY)
        entry["scripture"]["translation"] = bad
        try:
            validate(entry)
        except licence.LicenceError as exc:
            assert bad in str(exc)
        else:
            raise AssertionError(f"{bad} rendered despite being disallowed")


def test_csb_without_its_notice_is_refused():
    """The caption is where the notice must appear, so the caption is what we check."""
    entry = copy.deepcopy(ENTRY)
    entry["scripture"]["translation"] = "CSB"
    try:
        validate(entry)
    except licence.LicenceError as exc:
        assert "notice" in str(exc)
    else:
        raise AssertionError("a CSB card rendered with no copyright notice in its caption")

    entry["caption"] += "\n\n" + licence.NOTICES["CSB"]
    validate(entry)  # with the notice present it must pass


def test_hook_may_not_be_the_quote_repunctuated():
    """A reworded quote presented as written copy is the one promise this page makes."""
    entry = copy.deepcopy(ENTRY)
    entry["hook"] = entry["quote"]["text"].upper().replace(";", ",") + "!"
    try:
        validate(entry)
    except ProvenanceError as exc:
        assert "hook is the quote" in str(exc)
    else:
        raise AssertionError("a hook that was just the quote re-punctuated was accepted")


def test_render_produces_five_square_slides():
    with tempfile.TemporaryDirectory() as tmp:
        paths = render_post(ENTRY, Path(tmp))
        assert len(paths) == len(SLIDES) == 5
        for path in paths:
            assert Image.open(path).size == (1080, 1080)


def test_every_entry_in_the_quarter_renders():
    """Catches a typo'd background filename or card_type before batch day."""
    with tempfile.TemporaryDirectory() as tmp:
        for entry in load_quarter(CONTENT / "2026-q4.yaml"):
            render_post(entry, Path(tmp))


if __name__ == "__main__":
    for name, fn in sorted(globals().items()):
        if name.startswith("test_"):
            fn()
            print(f"ok  {name}")
    print("all checks passed")
