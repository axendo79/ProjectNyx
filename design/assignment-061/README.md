# Reject hidden rows at the empty replay prefix

An old-profile full read asked for events after zero. A synthetic
copy with only nonpositive positions thus appeared empty, even when
its original events and payloads were intact. Rebuild could discard
the entire derived view and report success. On mixed negative and
positive positions, predecessor checks sometimes caught this later.

The [schema](../../schema.sql) requires a positive applied position.
[ADR 0014 sections 8–10](../../decisions/0014-cross-belief-reducer-and-hash-lineage.md)
require ordered complete recovery, atomic publication and version
isolation. The [reader](../../src/nyx/storage.py) now makes one bounded
probe for a row at or below zero inside the existing transaction when
starting from the empty prefix. A hit raises an integrity error before
the pending reader can return a shortened log.

This covers complete reads and first pending publication on projectors
0 through 3 and full rebuilds on 1 through 3. There is no new recovery
API for projector 0. Unindexed positive starting offsets and positive
gaps retain the prior behavior. Strict raw storage and the separate
[enrolled discovery precondition](../assignment-059/README.md) keep
their own checks. No rowid, hash, source byte, cutoff or authority
marker is rewritten.

## Reproduce

    python -B -m pytest -q tests/test_replay_origin.py tests/test_event_integrity.py tests/test_legacy_publication_scaling.py

The [regressions](../../tests/test_replay_origin.py) use a single
pending event when publication is withheld. Trying to seed several
unpublished submissions first hit the existing append guard. With
the corrected fixture 32 cases failed and twelve controls passed on
the parent. All 44 passed on the revision. The failures included
previous refusals reporting a different cause.

Independent testing exercised 83 layouts in legacy transaction mode
and explicit autocommit, both with caller savepoints and with adapter
ownership. The 39 empty or positive controls matched, including sparse
positions. All 44 malformed inputs now failed complete, first-pending
and whole-view reads. Previously 26 could appear empty. Across 90
affected rebuilds and 24 first publications, failures rolled back,
preserving logical dumps. The prior code committed a changed logical
state in 36 of the rebuilds.

## Limits

Pending work at an existing positive anchor still checks that anchor
and the suffix. It cannot certify the untouched prefix. Separate
independent verification accepted 20 malformed copies in this
matrix. Eight even reported current. Keep verifier coverage separate.

## Retry boundary

In separate application probes all 28 exact attempts returned the
original pair from storage. All 14 strict lookups matched and 28
changed-reference conflicts refused. Four negative tips and four
negative-progress controls failed later when publication status
rejected a negative position. No source or projection changed.
The client cannot present a verified publication on that input.
Returning a successful receipt with unknown status would require
a decision about the client response and its consumers. No new
successful response or retry policy is introduced here.

## Validation and continuity

- [Parent #94](https://github.com/axendo79/ProjectNyx/pull/94) at `3f7a9bc173f5e961354682fdc43086de18eea7e6`.
  [Implementation](https://github.com/axendo79/ProjectNyx/commit/6d5d9b9cc3a53c03954cae4999f1f672ff463dd1) on `codex/assignment-061`.
  [Draft review](https://github.com/axendo79/ProjectNyx/pulls?q=is%3Apr+head%3Acodex%2Fassignment-061).
- Cloud Linux with CPython 3.14.2, SQLite 3.50.4 and pytest 9.2.0.
  Focused checks recorded 872 passed, 9 skipped in 72.03s (0:01:12). Full
  `python -B -m pytest -q -rs` recorded 3653 passed, 9 skipped in 717.03s (0:11:57).
  One legacy recovery, four representation, two lineage and two legacy
  checkpoint cases remained skipped. The cumulative validation checkout at [044 review](https://github.com/axendo79/ProjectNyx/commit/66309c44349bd9a31df7af3af04bc32c38f2bc14) plus
  the portability fix and ordered implementation patches had identical source and tests.
  Its 35 differences were documentation and measurement files.
  The fresh branch check recorded 1329 passed, 8 skipped in 115.36s (0:01:55)
- `python -B scripts/check_docs.py --fix-none --quiet` reported zero
  failures with 80 baseline items and 102 design items unchecked before
  implementation commit. Normal repository hooks apply.
- Worktree `/workspace/ProjectNyx-061`, common Git directory
  `/workspace/ProjectNyx/.git`. The Cloud ledger, checksums, patch,
  full-history bundle and validation logs are in `/workspace/work/resume`
  under `061`. Authority and integration decisions remain separate.
