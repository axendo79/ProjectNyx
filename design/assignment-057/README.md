# Verify the full strict position sequence

The independent [audit](../../scripts/verify_store.py) could accept a
projector 4 log with three valid event and payload pairs at SQLite
positions 1, 2 and 7. Even when the publication anchor named the second
event correctly, strict storage replay rejected the same history.
A publication before the gap does not exempt the suffix from
[ADR 0036 S6 and V5](../../decisions/0036-strict-payload-keys.md).

For projector 4, compare the observed positions in the existing
ordered read with the sequence starting at one. A mismatch records a
coverage failure at the first affected event. The report keeps the
observed append and applied positions, sets freshness to unknown and
withholds the unpublished count. Independent reconstruction and
other integrity checks continue. No extra query, shared production
validator, schema field, event hash input or change to healthy counts
is required. This check applies with or without a discovery index.

## Reproduce

    python -B -m pytest -q tests/test_strict_positions.py tests/test_strict_verifier.py

The [new tests](../../tests/test_strict_positions.py) create disposable
copies with explicit rowids at insertion. They check the original
fields, triggers, foreign keys and SQLite integrity. A separate
case damages the final payload. On the parent, eleven cases failed
and two valid controls passed. Some invalid checkpoints already
failed for another reason. All thirteen cases passed after the fix.
The two valid pending reports matched their previous serialization
after normalizing the database label. The command-line audit,
connection audit and standalone checks agree. Read transactions
survive verification and the tests trap production replay calls.

An independent comparison across 32 configurations used projectors
0 through 4 without discovery and 2 through 4 with discovery. All eight
clean reports matched exactly. All six malformed projector 4 copies
failed verification, including the pending gap. Ordinary older reports
were unchanged. On enrolled projector 4, twelve checks across three
malformed layouts refused verified access and session reads. These
are deliberately constructed layouts. They provide no evidence that
a normal writer generates them.

## Remaining work

The older discovery audit needs its own check under ADR 0037.
Neither this audit nor its refusal repairs source or derived data.
Full-log verification remains separate from ordinary bounded queries.
The maintainer's authority checkpoint is unchanged.

## Validation and continuity

- [Parent #90](https://github.com/axendo79/ProjectNyx/pull/90) at `0f3eeb843743523b0c78387e56fff8dfb8a06364`.
  [Implementation](https://github.com/axendo79/ProjectNyx/commit/3e8bc3cdae295aa40b8f406aa2418a4e5de47625) on `codex/assignment-057`.
  [Draft review](https://github.com/axendo79/ProjectNyx/pulls?q=is%3Apr+head%3Acodex%2Fassignment-057).
- Cloud Linux with CPython 3.14.2, SQLite 3.50.4 and pytest 9.2.0.
  Focused checks recorded 410 passed, 8 skipped in 41.59s. Full
  `python -B -m pytest -q -rs` recorded 3507 passed, 9 skipped in 593.64s (0:09:53).
  One legacy recovery, four representation, two lineage and two legacy
  checkpoint cases remained skipped. The cumulative validation checkout at [044 review](https://github.com/axendo79/ProjectNyx/commit/66309c44349bd9a31df7af3af04bc32c38f2bc14) plus
  the portability fix and ordered implementation patches had identical source and tests.
  Its 31 differences were documentation and measurement files.
  The fresh branch check recorded 909 passed, 8 skipped in 102.38s (0:01:42)
- `python -B scripts/check_docs.py --fix-none --quiet` reported zero
  failures with 80 baseline items and 102 design items unchecked before
  implementation commit. Normal repository hooks apply.
- Worktree `/workspace/ProjectNyx-057`, common Git directory
  `/workspace/ProjectNyx/.git`. The Cloud ledger, checksums, patch,
  full-history bundle and validation logs are in `/workspace/work/resume`
  under `057`. Authority and integration decisions remain separate.
