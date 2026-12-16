# Assignment 045 — Release temporary verifier trees on return

[Change](../../scripts/verify_store.py) · [Tests](../../tests/test_root_lifetime.py)
· [Measurements](allocations.jsonl) · [Repeat the probe](REPRODUCE.md)

## What changed

The independent [ADR 0025](../../decisions/0025-incremental-result-commitment.md)
map reconstruction creates a local recursive function. The function
held its own closure, including the list of every leaf digest. After
each completed reconstruction the list could remain alive until Python
ran cyclic garbage collection. This occurred on failure as well.

The verifier now unbinds the recursive function in a `finally` block
after it unwinds. Construction, routing, collision checks, all historical
members and report contents stay the same. There is no warm root,
trusted stored hash, cross-call cache or forced collection. A caller
retaining a traceback can still retain frame locals.

## Reproduction and review

Run `python -B -m pytest -q tests/test_root_lifetime.py tests/test_verify_store.py`.
Before the change three weak-reference tests found eight live leaf
digests each after success, a forced routing collision and an interrupted
branch. After the change each found zero, with automatic cyclic
collection disabled. The control compares every prefix through 64
members, a changed historical value and the repeated original. It
counts all reconstructed leaves while refusing normal tree operations
inside the verifier.

A separate bit-by-bit reconstruction and standard-library hash oracle
matched 132 maps and 66 reordered inputs, including a 256-level tree.
Digest operation sequences, six error types and messages, and five
injected exception identities agreed across both versions. At three
interruption points the old implementation retained 257 leaf digests
after traceback release. The revised implementation retained zero.

Independent store checks on projectors 3 and 4 compared clean reports
and seven damaged copies per projector after normalizing paths.
Both implementations detected all fourteen corruptions, including
unreachable and active node damage, a missing node, a replaced root,
a missing expiry relation, changed discovery text and a damaged cached
header. Source database hashes stayed unchanged.

## Measured scope

The baseline is [041](https://github.com/axendo79/ProjectNyx/commit/dfda0d290d99089451de3eaec749d8f4c1f16dcb).
The intervening changes introduce separate client readers. The probe
ran against the cumulative implementation with the same synthetic
writer clock. Each trial used a fresh process. For a journal,
`span` counts events per subject including its first mention. A read
compares two identical passes over original request frames. The table
shows peak traced Python bytes for three calls with ordinary collection.

| Input | Before | After |
| --- | ---: | ---: |
| 512-member full root | 376,897 | 133,345 |
| 512-member collision | 281,537 | 99,425 |
| Projector 3, 64 events, span 2 | 4,115,056 | 3,614,177 |
| Projector 4, 64 events, span 64 | 7,696,665 | 2,963,422 |
| Projector 3, 128 events, span 128 | 18,916,402 | 5,844,132 |
| Projector 4, 128 events, span 2 | 8,044,521 | 7,451,304 |

All 30 paired digests matched. In the 128-event concentrated case the
original census accumulated 32,899 then 65,798 leaf slots before an
automatic collection reduced the third count to 24,631. With automatic
collection disabled the count reached 98,697. The revised census found
zero at each boundary in all cases. Traced memory still includes other
live allocations, and runtime collection schedules vary. The results
measure this cause of delayed reclamation. They cannot establish a
process RSS bound or a latency improvement. Historical reconstruction
still reads all affected values.

## Validation and continuity

- [Parent #78](https://github.com/axendo79/ProjectNyx/pull/78) at `d9f1e4cc7e2ae1f4c0aea6d8fcf03873fcb79081`.
  [Implementation](https://github.com/axendo79/ProjectNyx/commit/033fa346e5e456fddcb2f34707448ed08b400fa7) on `codex/assignment-045`.
  [Draft review](https://github.com/axendo79/ProjectNyx/pulls?q=is%3Apr+head%3Acodex%2Fassignment-045).
- Cloud Linux with CPython 3.14.2, SQLite 3.50.4 and pytest 9.2.0.
  Focused checks recorded 172 passed, 8 skipped in 23.77s. Full
  `python -B -m pytest -q -rs` recorded 3190 passed, 9 skipped in 541.40s (0:09:01).
  One legacy recovery, four representation, two lineage and two legacy
  checkpoint cases remained skipped. The cumulative validation checkout at [044 review](https://github.com/axendo79/ProjectNyx/commit/66309c44349bd9a31df7af3af04bc32c38f2bc14) plus
  the portability fix and ordered implementation patches had identical source. A subsequent Windows ZIP fixture correction retained all seven byte hashes on Linux and passed separate document tests before the fresh branch check.
  Its 4 differences were documentation and measurement files.
  The fresh branch check recorded 206 passed in 11.46s
- `python -B scripts/check_docs.py --fix-none --quiet` reported zero
  failures with 80 baseline items and 102 design items unchecked before
  implementation commit. Normal repository hooks apply.
- Worktree `/workspace/ProjectNyx-045`, common Git directory
  `/workspace/ProjectNyx/.git`. The Cloud ledger, checksums, patch,
  full-history bundle and validation logs are in `/workspace/work/resume`
  under `045`. Authority and integration decisions remain separate.
