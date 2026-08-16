# CSB (or NASB) for modern Scripture, never ESV

The ESV is the obvious default for this material and audience, so its absence needs
explaining. Crossway's standard guidelines allow **500 verses, not more than half of any one
book, and not 25% or more of the total text of the work.** CSB and NASB each allow **1,000
verses at up to 50%**. On a quote card whose visible content is largely one verse, the
percentage ceiling — not the verse count — is what binds, and ESV's is half of CSB's.

**Correction, recorded deliberately.** This ADR previously claimed Crossway permits
non-commercial use only. That is wrong: the non-commercial restriction governs the **ESV API**
at api.esv.org, and the licenses-to-organisations policy governs **translation rights**. Neither
applies to quoting the ESV in a caption. The conclusion survives on the percentage ceiling
alone, but the false premise is noted here rather than quietly deleted, because an ADR is a
premise later decisions get reasoned *from* — and a wrong premise supporting a right
conclusion is the kind of error nothing ever contradicts.

## Consequences

Choosing CSB costs nothing and doubles the headroom on the constraint that actually binds.

Public-domain translations (KJV, BSB, ASV, WEB) remain unrestricted and are preferred for
Puritan-era material, where the archaic register matches the quote. Any caption quoting CSB
or NASB must carry that translation's copyright notice; see `docs/LEGAL.md`.
