# Preserve the last publication when the event log cannot be rebuilt

The pending reader starts after position zero. On deliberately
constructed copies containing only positions −2, −1, 0 it returned
nothing. A projector 3 recovery could commit empty discovery and
projection tables, then tell the caller that verification failed.
The event and payload rows remained intact. A second case used 1, 2,
7 with event 7 after the requested cutoff. Incremental publication
would reject the gap, but an earlier rebuild could succeed.

[ADR 0037 O9](../../decisions/0037-o3-mention-discovery.md) governs
joint publication. Its full replay requirement includes the suffix.
In the same write transaction, [rebuild](../../src/nyx/storage.py)
checks the minimum position, maximum position and event count before
clearing an enrolled projector 2 or 3 publication. For N distinct
integer rowids, a nonempty set with endpoints 1 and N necessarily
contains every position from 1 through N. A true empty store remains
valid. The check issues three aggregate subqueries once per selected
rebuild. Counting rows can cost work growing with the database.

The positional precondition replaces no replay or verification step.
The routine still checks recorded payloads, event identities, hashes,
lineage and all selected membership. It does not authorize a recovery
from an old checkpoint or infer desired indexes from present rows.
Projector 4 retains strict raw verification. Unenrolled rebuilds, live
queries and retry lookup are separate paths.

## Regression and independent checks

    python -B -m pytest -q tests/test_discovery_rebuild_positions.py tests/test_discovery_publication.py

[Regressions](../../tests/test_discovery_rebuild_positions.py)
initially had 41 failures and two passes. Some malformed layouts
already refused later or with a different error. All 43 now pass.
The tests exercise both owner paths, early and full cutoffs, a tied
prefix, the SQLite signed maximum, repair of missing derived rows
and receipt recovery without an affirmative session result.

An independent comparison of 402 observations across two revisions
confirmed the following results.

- All 20 previously accepted malformed enrolled owner rebuilds or
  reconciliations refused. All 32 malformed enrolled 2 and 3 owner
  cases preserved the original publication.
- Eight client recoveries that previously changed the stored view
  before returning an error now preserve it. All 56 damaged client
  recovery cases preserved the source and its prior projection.
- All 104 successful exact standalone receipts matched. Four retry
  responses failed on both versions when the final stored position
  was negative. A returned pair is no assurance of log integrity.
  Positional freshness alone cannot certify a verified read.

An additional 60 checks covered 48 corrupted layouts, four empty
stores, four selective recoveries preserving unrelated versions
across 16 tables and four trigger-induced failures with successful
retries. No operational store was opened. These cases demonstrate
corruption handling on synthetic copies and provide no evidence
that an ordinary writer generates these positions.

## Outstanding boundaries

Unindexed old projectors can also mistake a wholly nonpositive log
for empty input. Investigate the common lower bound separately from
the enrolled contiguous sequence. Bounded live discovery needs its
own first-event guard. All authority checkpoints remain pending.

## Validation and continuity

- [Parent #92](https://github.com/axendo79/ProjectNyx/pull/92) at `e4313b922648196d0bb06f3a9fc7a8ffbf4f573d`.
  [Implementation](https://github.com/axendo79/ProjectNyx/commit/85dd86612186cd742b34eddb045661fd2737e93f) on `codex/assignment-059`.
  [Draft review](https://github.com/axendo79/ProjectNyx/pulls?q=is%3Apr+head%3Acodex%2Fassignment-059).
- Cloud Linux with CPython 3.14.2, SQLite 3.50.4 and pytest 9.2.0.
  Focused checks recorded 503 passed, 9 skipped in 50.09s. Full
  `python -B -m pytest -q -rs` recorded 3568 passed, 9 skipped in 650.71s (0:10:50).
  One legacy recovery, four representation, two lineage and two legacy
  checkpoint cases remained skipped. The cumulative validation checkout at [044 review](https://github.com/axendo79/ProjectNyx/commit/66309c44349bd9a31df7af3af04bc32c38f2bc14) plus
  the portability fix and ordered implementation patches had identical source and tests.
  Its 33 differences were documentation and measurement files.
  The fresh branch check recorded 970 passed, 8 skipped in 120.18s (0:02:00)
- `python -B scripts/check_docs.py --fix-none --quiet` reported zero
  failures with 80 baseline items and 102 design items unchecked before
  implementation commit. Normal repository hooks apply.
- Worktree `/workspace/ProjectNyx-059`, common Git directory
  `/workspace/ProjectNyx/.git`. The Cloud ledger, checksums, patch,
  full-history bundle and validation logs are in `/workspace/work/resume`
  under `059`. Authority and integration decisions remain separate.
