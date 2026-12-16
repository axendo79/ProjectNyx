# Discovery audits reject a discontinuous publication history

A projector 3 session response could call itself complete with three
events at positions 1, 2 and 7. The client used an event count for
the historical prefix and a stored position to filter attribution.
The resulting response omitted the final event. The independent
verifier had accepted the log and its position-2 discovery index.

[ADR 0037 O9 and O10](../../decisions/0037-o3-mention-discovery.md)
require complete independent verification of a replayable publication.
The [audit](../../scripts/verify_store.py) now checks the existing
ordered positions for projector 2 or 3 when discovery rows are present
or the caller explicitly requests discovery verification. Projector 4
already receives the [strict check](../assignment-057/README.md).
The two paths produce only one position finding per damaged log.

A corrupt progress row can prevent reconstruction. Discovery coverage
now reports that failure while still checking positions, required
access paths and readiness availability. It never compares a guessed
empty state to the index. Verified client reads refuse before building a
response. This work leaves ordinary unindexed older audits, production
queries, exact retries and source bytes alone.

## Regression evidence

    python -B -m pytest -q tests/test_discovery_positions.py tests/test_discovery_audit.py

[New cases](../../tests/test_discovery_positions.py) first showed
13 failures and five passes. An initial fix still missed the position
finding on two broken checkpoints. All 18 passed after separating
position checks from successful reconstruction.

Independent testing covered 32 layouts on three revisions. Eight
healthy reports matched exactly. The six malformed enrolled 2 and 3
layouts newly failed. Six corresponding explicit audits on unindexed
copies reported both missing readiness and the gap. Ordinary unindexed
reports stayed identical. Across three damaged projector 3 histories,
twelve checks refused verified access and session reads.

In 69 additional copies across projectors 2 through 4, twelve clean
reports matched across revisions. All 57 malformed copies reported a
position failure and unknown freshness. Nine had matching but shifted
progress and build anchors. Twelve combined-damage cases retained
independent findings for payloads and access paths. A signed 64-bit
maximum final position was included. Verification left source and copy
bytes intact. Production replay and membership were trapped.

## Limits

This is an explicit audit over the complete stored log. It makes no
claim that a bounded live query can detect every interior gap.
Rebuilding and handling damaged first positions on live queries are
separate work. No authority or activation marker changes here.

## Validation and continuity

- [Parent #91](https://github.com/axendo79/ProjectNyx/pull/91) at `9b05be612cec4128fa53e3bda585e3b90a70195a`.
  [Implementation](https://github.com/axendo79/ProjectNyx/commit/484401d4e0024013fa45a0d15a6cf4d27c8ae240) on `codex/assignment-058`.
  [Draft review](https://github.com/axendo79/ProjectNyx/pulls?q=is%3Apr+head%3Acodex%2Fassignment-058).
- Cloud Linux with CPython 3.14.2, SQLite 3.50.4 and pytest 9.2.0.
  Focused checks recorded 428 passed, 8 skipped in 40.19s. Full
  `python -B -m pytest -q -rs` recorded 3525 passed, 9 skipped in 611.41s (0:10:11).
  One legacy recovery, four representation, two lineage and two legacy
  checkpoint cases remained skipped. The cumulative validation checkout at [044 review](https://github.com/axendo79/ProjectNyx/commit/66309c44349bd9a31df7af3af04bc32c38f2bc14) plus
  the portability fix and ordered implementation patches had identical source and tests.
  Its 32 differences were documentation and measurement files.
  The fresh branch check recorded 927 passed, 8 skipped in 99.15s (0:01:39)
- `python -B scripts/check_docs.py --fix-none --quiet` reported zero
  failures with 80 baseline items and 102 design items unchecked before
  implementation commit. Normal repository hooks apply.
- Worktree `/workspace/ProjectNyx-058`, common Git directory
  `/workspace/ProjectNyx/.git`. The Cloud ledger, checksums, patch,
  full-history bundle and validation logs are in `/workspace/work/resume`
  under `058`. Authority and integration decisions remain separate.
