# 04 — A failed publish never republishes itself

**What to build:** A Post that fails partway through publishing lands in a terminal state
a human has to look at, and is never retried automatically.

The dangerous case is a timeout on the final `media_publish` call: Meta most likely *did*
publish, so retrying posts the carousel twice. Treat an ambiguous failure as published-
unknown, not as failed-so-try-again. Today only `PublishError` is caught, so any other
exception — a network drop, a bad row — escapes and the Post is left mid-flight.

Also stop the publish blocking the bot: the Graph API calls plus their fixed wait run for
seconds, during which approvals go unanswered.

**Blocked by:** 02 — the new states are only safe behind guarded transitions.

**Status:** done

- [x] A Post in flight is distinguishable from one pending and one that failed
- [x] Any exception during publish leaves the Post in a state that needs a human, and tells you on Telegram
- [x] A timeout on the final publish call is never automatically retried
- [x] The bot still answers approvals while a publish is in progress

## Comments

Two new statuses. `publishing` is claimed before a single Graph API call goes out, which is
what makes an in-flight post distinguishable from one waiting and one that failed — and what
makes a process that dies mid-call leave the post visibly stuck instead of looking approved
and due. `failed` is terminal: neither `approved_slots` nor `next_post` will ever pick it up.

Every failure lands in `failed`, including ones that clearly published nothing. That is
deliberate rather than lazy: the decision belongs to the last call, `media_publish`, which is
not reversible and whose timeout more likely means Meta published and lost the response than
that nothing happened. Automatic recovery cannot tell the two apart, so it does not get to
try. A pre-flight `check_urls` 404 could in principle be distinguished and auto-recovered —
worth doing only if it turns out to happen often, and it needs a second exception type in
`publish.py` to be safe.

`except Exception` is broad on purpose: the old code caught only `PublishError`, so a network
drop or a missing row escaped and left the post mid-flight forever. The operator message names
the exception type and says plainly that Meta may have published anyway — if it did, the post
has to be recorded, or the checkerboard counts that card type as unposted and repeats it.

`rearm` now also sweeps posts left in `publishing` by a crash into `failed` and reports them,
so the new state cannot become a place things go quietly missing.

`asyncio.to_thread` around `pub.publish` (roadmap item 5, folded in here) — it is blocking
requests plus a fixed 5s wait, during which the bot answered no approvals.

Three new tests, 16 passing in the queue suite: an in-flight post is never re-armed, a failed
post is neither re-armed nor re-offered, and a failure leaves `posted_ord` untouched so parity
still reads from the real last-posted.

Not runtime-verified: `python-telegram-bot` is not installed on this laptop, so `publish_job`
and `rearm` are syntax-checked only.
