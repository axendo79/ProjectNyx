# Assignment 006 — Avoid repeated candidate index reads

[Reader](../../src/nyx/storage.py) · [Regression tests](../../tests/test_candidate_read_work.py) ·
[Paired samples](comparison.jsonl) · [Development state](../development.md)

## Scope

A belief with many prior readings paid for a fresh root inventory and
overlapping tree paths for each candidate in the same transaction.
`read_candidate_sets` now loads the inventory once. The private helper checks
each candidate against its index and checks every ending against the stored
relation, including absence for live candidates. The named reader retains
its independent snapshot. No object is shared beyond that call. The public
detail path still performs its separate discovery check.

No change to transactions, standing, full chronological verification,
schemas, report bytes, selectors, published history or the append path.
This targets the direct read cost identified in the
[earlier evaluation](../assignment-004/evaluation.md). End-to-end service
latency includes other work, especially history verification.

## Reproduction

Use a separate checkout of the [parent](https://github.com/axendo79/ProjectNyx/pull/39)
at `7caf666ae73bb4666aa4b4130f5247baeca38935`. Copy just the
[probe](../../scripts/probe_candidate_reads.py) into its scripts directory.
Run these commands in each checkout on the same host.

```sh
python -IB scripts/probe_candidate_reads.py --projector-version 3 --sizes 16 64 128 256 --repeat 5
python -IB scripts/probe_candidate_reads.py --projector-version 4 --sizes 16 64 128 256 --repeat 5
```

Synthetic replacement chains have one mention, one live candidate and
N−2 retained candidates. Each sample uses a fresh database and independent
audit. A traced read counts SQL work, five subsequent reads give medians
and a separate read measures peak traced Python allocations. Excludes
generation, audit, SQLite native allocations and process startup. Times
can vary on the shared Cloud host. Compare raw CPU and wall timings, SQL
counts and canonical SHA-256 per path in the paired samples.

| Projector | Events | Roots before | Roots after | Node reads before | Node reads after | Relation checks each | CPU before ms | CPU after ms | Python peak before B | Python peak after B |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 3 | 16 | 17 | 2 | 276 | 124 | 15 | 24.40 | 10.16 | 822,789 | 606,119 |
| 3 | 64 | 65 | 2 | 1,425 | 508 | 63 | 90.22 | 38.55 | 2,854,602 | 2,470,924 |
| 3 | 128 | 129 | 2 | 3,114 | 1,020 | 127 | 148.93 | 63.73 | 7,661,171 | 4,938,704 |
| 3 | 256 | 257 | 2 | 6,783 | 2,044 | 255 | 386.24 | 152.59 | 15,904,318 | 9,940,285 |
| 4 | 16 | 17 | 2 | 276 | 124 | 15 | 19.48 | 10.50 | 735,866 | 607,686 |
| 4 | 64 | 65 | 2 | 1,425 | 508 | 63 | 84.36 | 44.22 | 2,848,825 | 2,474,044 |
| 4 | 128 | 129 | 2 | 3,114 | 1,020 | 127 | 190.28 | 86.14 | 6,651,778 | 4,941,792 |
| 4 | 256 | 257 | 2 | 6,783 | 2,044 | 255 | 445.42 | 130.76 | 12,137,904 | 9,937,852 |

These are detail reads. Across both paths, all 16 result digests matched
and distinct node counts and relation checks were unchanged. At 256 events
the detail query still performs 255 relation checks and 2,044 node reads.
This deliberately retains work that can catch a corrupt relation.

## Validation and handoff

- `codex/assignment-006` in `/workspace/ProjectNyx-006` shares
  `/workspace/ProjectNyx/.git`. [Implementation](https://github.com/axendo79/ProjectNyx/commit/0086d045c290324f63990781cad971335278ee7a) and
  [draft review](https://github.com/axendo79/ProjectNyx/pulls?q=is%3Apr+head%3Acodex%2Fassignment-006).
  Logs, staged diffs, checksums, bundle and patch under `/workspace/nyx006`.
- On the parent reader the two new root-count tests failed with four loads
  instead of one. All 14 focused tests passed after the change. The larger
  reader, selector and docs run passed 341 tests on this branch.
- Independent differential review compared 384 results over 30 prefixes
  including mixed histories. All 88 corruption comparisons matched.
  Checked caller savepoints, autocommit cleanup, changed publications and
  fresh detection after mutations. No change to the independent verifier.
- Linux, Python 3.14.2, SQLite 3.50.4, pytest 9.2.0.
  `python -B -m pytest -q -rs` passed 2,728 tests in 434.31 seconds with
  the same nine skips as the 2,711-pass parent (one legacy recovery, four
  representation, two lineage, two legacy checkpoint). The cumulative test
  checkout was byte-identical for all code and tests. Only the six 005
  documentation files differed. Reran docs checks on the assembled branch.
  `python -B scripts/check_docs.py --fix-none --quiet` reported zero failures with 80 unchecked baseline and 102 unchecked design items.
  Inspect status and staged diffs and retain the normal pre-commit hook.
- A missing indexed candidate referenced by a belief produced a TypeError
  on both versions. This pre-existing diagnostic defect requires a separate
  regression and fix. Independent exhaustive verification rejected those
  damaged copies. No adoption or authority decision is implied.
