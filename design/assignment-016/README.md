# Assignment 016 — Interrupted writes and oversized receipts

[Transport](../../scripts/local_transport.py) · [Tests](../../tests/test_local_receipts.py)
· [Operator check](../../examples/local/README.md#inspect-a-missing-write-reply)

## Failure and recovery

A valid short request can exceed the response limit. On each projector,
a compact agent recorded three small events followed by a mention whose
event ID contained 15,500 two-byte characters. The fourth request took
31,301 bytes. A subsequent batch retried the first three events and added
a correction. Each retry includes publication metadata that repeats the
long event ID, expanded by ASCII JSON escaping. The 1,532-byte request
produced a 563,988-byte success response. Event five had already been
published before the transport replaced the reply with a limit response.

With publication interrupted after the append, the original response took
562,438 bytes. The transport returned the same HTTP 413 response and lost
the zero-based index 3. The [read-only check](../assignment-014/README.md)
reported three published matches and a pending fourth entry. An exact
retry preserved the pending state. Explicit recovery in the disposable
lab published event five with all four retained event hashes unchanged.

The fallback still returns `limit`, `complete=false` and
`retain_requests=true`. It also preserves `uncertain_index` when supplied
as a non-boolean integer equal to the number of preceding receipts on
a response marked for retention. It copies no receipt bodies. Input
and output ceilings, ordinary replies, admission, authorization, commit
order and retry semantics are unchanged. An index indicates where the
attempt stopped. It cannot establish whether that entry committed.

## Evidence

Run `python -B -m pytest -q tests/test_local_receipts.py -k 'oversized or fallback'`.
With the prior transport, both interruption cases and the index guard
failed while both already-published controls passed. All five passed
after correction. The test checks malformed indices, refusal size, loss
of a reply on repeated pure retries, successful publication and interrupted
publication, followed by explicit recovery.

Independent process review ran eight synthetic standard-input scenarios
across projectors 3 and 4. Compact interrupted and rejected submissions
retained index 3. The checker distinguished pending from absent at the
observed tip. The standard profile retained index 11 for a twelve-entry
interruption. A stale exact retry still exceeded the response limit and
had no uncertain index. Individual retries returned the pending state.
Three unauthorized roles saw no details in the denial checks. Final
audits passed. Do not use a missing index to infer successful publication.

This keeps an existing diagnostic visible within the output cap. The
service still constructs and encodes the original response in memory.
The cap does not limit temporary allocations. Large responses may remain
unavailable to the caller. Save original frames and check them separately.

## Validation and continuity

- `codex/assignment-016` in `/workspace/ProjectNyx-016` shares
  `/workspace/ProjectNyx/.git`. Parent [PR 49](https://github.com/axendo79/ProjectNyx/pull/49)
  at `36f19f2f5211f18e61a2b3bab9fdc7a9eb66a3e9`. [Implementation](https://github.com/axendo79/ProjectNyx/commit/112bef91526e5a9c6bc62adc5a11e49f95695178) and
  [review status](https://github.com/axendo79/ProjectNyx/pulls?q=is%3Apr+head%3Acodex%2Fassignment-016).
  Cloud logs, patch, Git bundle and checksums are under `/workspace/nyx016`.
- Cloud Linux, Python 3.14.2, SQLite 3.50.4 and pytest 9.2.0.
  `python -B -m pytest -q -rs` passed 2,881 tests in 1132.45 seconds.
  The same nine skips as the 2,876-pass parent covered one legacy
  recovery case, four representation cases, two lineage cases and two
  legacy checkpoint cases. All code and tests matched the cumulative validation checkout. Six earlier documentation files differed.
- The related service, recovery, package, contention and receipt suite passed 80 tests.
  `python -B scripts/check_docs.py --fix-none --quiet` reported zero failures with 80 unchecked baseline and 102 unchecked design items.
  The normal repository hook checked each staged change. Earlier
  authority and integration checkpoints remain separate.
