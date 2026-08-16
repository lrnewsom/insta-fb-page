# Creation runs on the laptop; the server only publishes

The obvious shape for "an AI agent that runs my Instagram page" is a daemon on a server
that researches, writes, renders and posts. We split it instead: a **Studio** half that runs
on the laptop in quarterly bursts and does all the creating, and a **Poster** half that runs
continuously on a free VM and is deliberately incapable of creating anything. They share a
git repo and nothing else.

## Considered Options

A server-resident agent was rejected on two grounds. The server can genuinely be free —
GCP's `e2-micro` is permanently so — but **LLM inference is not**; a headless daemon calling
an API bills per token indefinitely, and a 1GB VM cannot run a local model worth using.
Second, the creative work here is bursty and quarterly, which is a poor fit for a daemon,
and the quote curation is the part a human most wants to be inside.

## Consequences

The Poster needs no model access, no rendering stack and no secrets beyond publishing
credentials, so it stays within the free tier indefinitely. The cost is that new content
cannot appear without a laptop session — which is the intended cadence, not a limitation.
