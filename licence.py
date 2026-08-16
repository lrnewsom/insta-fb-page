"""Translation licensing rules, in one place, with no dependencies.

Shared by the studio (which refuses to render a non-compliant card) and the poster
(which refuses to enqueue one). It lives at the repo root and imports nothing so that
the always-on poster does not need Pillow just to check a caption.

docs/LEGAL.md is the prose; this is the enforcement. Keep them in step.
"""
from __future__ import annotations

# No notice owed. Public domain in the US.
PUBLIC_DOMAIN = frozenset({"KJV", "BSB", "ASV", "WEB"})

# Usable up to 1,000 verses without written permission, but the publisher's notice must
# appear where the quotation appears — for us, the caption. The value is a distinctive
# substring of that notice, used to check the caption actually carries it.
NOTICE_REQUIRED = {
    "CSB": "Holman Bible Publishers",
    "NASB": "The Lockman Foundation",
}

ALLOWED = PUBLIC_DOMAIN | frozenset(NOTICE_REQUIRED)

# Verbatim from the publishers' permissions pages. Do not paraphrase these — the
# trademark sentence in particular is the publisher protecting a mark, and its absence
# is what a rightsholder notices.
NOTICES = {
    "CSB": (
        "Scripture quotations marked CSB have been taken from the Christian Standard "
        "Bible®, Copyright © 2017 by Holman Bible Publishers. Used by permission. "
        "Christian Standard Bible® and CSB® are federally registered trademarks of "
        "Holman Bible Publishers."
    ),
    "NASB": (
        "Scripture quotations taken from the (NASB®) New American Standard Bible®, "
        "Copyright © 2020 by The Lockman Foundation. Used by permission. "
        "All rights reserved. www.Lockman.org"
    ),
}


class LicenceError(ValueError):
    """The entry would publish Scripture we are not licensed to publish that way."""


def check(entry: dict) -> None:
    """Raise unless this entry's translation is permitted and its caption compliant.

    Runs at render time AND at enqueue time. Rendering alone is not enough: captions
    are read straight from YAML by the poster, so a caption edited after rendering
    would otherwise ship without its notice.
    """
    translation = ((entry.get("scripture") or {}).get("translation") or "").strip()
    post_id = entry.get("id", "<no id>")

    if translation not in ALLOWED:
        raise LicenceError(
            f"{post_id}: translation {translation!r} is not permitted. "
            f"Allowed: {', '.join(sorted(ALLOWED))}. See docs/LEGAL.md"
        )

    marker = NOTICE_REQUIRED.get(translation)
    if marker and marker not in (entry.get("caption") or ""):
        raise LicenceError(
            f"{post_id}: {translation} requires its copyright notice in the caption.\n"
            f"Append:\n{NOTICES[translation]}"
        )
