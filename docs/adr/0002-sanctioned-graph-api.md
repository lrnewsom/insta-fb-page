# Publish through Meta's Graph API, and serve slide images over HTTPS

Instagram's own app uploads image binaries directly, and reverse-engineered clients such as
`instagrapi` expose that private API. We use the **public Graph API** instead, which does not
accept uploads at all — you supply a public `image_url` and Meta's servers fetch it. This is
why rendered slides are committed and served over HTTPS rather than simply posted.

## Consequences

A whole hosting concern exists that would otherwise not: `out/` is deliberately **not**
gitignored, and a 404 on those URLs is a silent publish failure rather than a loud one, so
publishing checks reachability before it starts.

The reason is worth stating plainly, because the reverse-engineered path looks strictly
simpler and someone will eventually propose it: Meta fingerprints non-app clients, and
automated faceless pages are exactly what that enforcement targets. This page's account is
its entire asset — there is no other channel, list, or audience — so the cost of a ban is
total, and no amount of saved complexity justifies it.
