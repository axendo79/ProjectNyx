# Assignment 022 — Review evidence at one verified cutoff

[Experiment](../../examples/AGENT_MEMORY.md) · [Implementation](https://github.com/axendo79/ProjectNyx/commit/26633c4a6da3e0f42c1f203ecf5ca4efd0c57c13)
· [Tests](../../tests/test_trace_sources.py)

## Motivation

A trace already reports the candidate records and the ending relations.
To verify original event hashes and the attribution of an ending event, a
caller needed another request. In a synthetic exercise a trace observed
position 4. An expiry was then published. Looking up the correction event
observed position 5 and a different prefix on both projectors. Restart
alone had preserved the selection. Both reads were valid individually.

Request `include_sources` on `trace` for a map of direct support and
ending event IDs to their attribution in the same verified snapshot.
The map uses the existing attribution records from the one read transaction.
Membership is limited to returned candidates, their direct support and
their own endings. The reader checks the selected prefix and the relation's
target and position. A correction can both end one candidate and support
another. It appears once. No extra reader or publication is required.

This convenience omits unrelated events, mention origins that are not
direct support and the original payloads. For an envelope or a payload
still use `event`, compare agent, projector, cutoff, prefix, position
and hashes and start again if the prefix changed. Verify the original
external source separately. Multiple IDs, sessions or references do not
establish independent observations. A supplied edge or signal is an
external hypothesis. No trace can change candidate standing or establish
falsity. No durable graph, invalidation, expiry or priority rule was added.

## Evidence

Run `python -B -m pytest -q tests/test_trace_sources.py tests/test_agent_memory.py tests/test_local_service.py`.
The first seven new cases failed before the option existed. A simulated
publication interruption closed the owner, so the retry test was corrected
to restart the supervisor before repeating the exact request. Two further
checks reject misdirected endings. Both selectors cover shared corrections,
expiry, ties, missing intermediates, cycles, supplied signals, changed
attribution, stale publication versus explicit replay, access boundaries,
reply limits and the original wire format. The 64-entry service limit
still includes graph keys, support list entries and supplied signals.

A separate synthetic review used one observation supporting three claims,
a correction ending two and supporting a fourth, then one expiry ending
the remaining two. It recovered exactly three source records, compared
all six fields to receipts and the original events, and checked the same
prefixes against the prior client. Omission and explicit false returned
the same bytes as the older request. Interrupted publication, retry,
restart, recovery, Unicode, wrong types and exact response boundaries
also passed. Completeness describes the supplied graph at the selected
prefix. Neither unmentioned edges nor external provenance are verified.

## Validation and continuity

- `codex/assignment-022` in `/workspace/ProjectNyx-022` shares
  `/workspace/ProjectNyx/.git`. Parent [PR 55](https://github.com/axendo79/ProjectNyx/pull/55)
  at `e416abed2fd872327e83686371d3741aed63e3cf`. [Implementation](https://github.com/axendo79/ProjectNyx/commit/26633c4a6da3e0f42c1f203ecf5ca4efd0c57c13) and
  [review status](https://github.com/axendo79/ProjectNyx/pulls?q=is%3Apr+head%3Acodex%2Fassignment-022).
  Cloud logs, patch, Git bundle and checksums are under `/workspace/nyx022`.
- Cloud Linux, Python 3.14.2, SQLite 3.50.4 and pytest 9.2.0.
  `python -B -m pytest -q -rs` passed 2,936 tests in 895.52 seconds.
  The same nine skips as the 2,927-pass parent covered one legacy
  recovery case, four representation cases, two lineage cases and two
  legacy checkpoint cases. Source and tests matched the cumulative validation checkout. Fourteen earlier documentation and measurement files differed.
- 50 related cases passed on both selectors, including interruption and exact retry.
  `python -B scripts/check_docs.py --fix-none --quiet` reported zero failures with 80 unchecked baseline and 102 unchecked design items.
  The normal repository hook checked each staged change. Earlier
  authority and integration checkpoints remain separate.
