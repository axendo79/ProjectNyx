# Less CPU for the same digest syntax checks

[ADR 0025 sections 2 and 6](../../decisions/0025-incremental-result-commitment.md)
fix lowercase hexadecimal hashes and require independent reconstruction.
The [predicate](../../src/nyx/merkle.py) now uses a compiled full match for
exact built-in strings of length 64. The character class admits only
ASCII digits and lowercase a through f. A final newline cannot match.
String subclasses retain their previous length, iteration, short-circuit
and exception behavior. Every prior call site, proof check, recomputation,
stored-node audit and per-string lookup remains in place.

## Cost of a first historical read

In a preceding synthetic profile of 128 mention events, the predicate
ran 3,587 times with 233,155 generator resumptions. Retained-node checks
accounted for 80 ms of the 143 ms instrumented read. This motivated a
narrow experiment with no additional cache or retained evidence.

[Reproduce](REPRODUCE.md) the [82 records](results.jsonl) in trusted
clean copies. Six balanced pairs per history used the same disposable
projector 4 store in fresh interpreters. Imports and client creation
preceded timing. Each query reconstructed the prefix ending at event
three. Instrumentation ran separately. Predicate timings replayed the
exact sequences of input strings in the same process, including list
creation. Medians are in milliseconds, before and after.

| Synthetic history | Predicate calls | Predicate CPU | First read CPU | First read elapsed | Pairs with lower read CPU |
| --- | ---: | ---: | ---: | ---: | ---: |
| 8 mentions | 101 | 0.322 / 0.112 | 21.80 / 21.67 | 37.18 / 26.70 | 4 of 6 |
| 128 mentions | 3,587 | 10.779 / 3.068 | 114.52 / 115.87 | 149.13 / 140.07 | 3 of 6 |
| 128 events across 32 subjects | 2,937 | 7.921 / 1.821 | 202.50 / 182.36 | 245.54 / 214.32 | 4 of 6 |

All twelve medium-sized predicate pairs took less CPU. Read CPU
**increased** slightly in the 128-mention median. Concurrent suites
were active on the shared Cloud worker. These measurements do not
establish a general first-query improvement. Histories concentrated
on one subject still require repeated independent map reconstruction.

## Equivalence

    python -B -m pytest -q tests/test_digest_syntax.py tests/test_incremental_commitment.py tests/test_verify_store.py

The ten new [compatibility tests](../../tests/test_digest_syntax.py)
passed before and after. Independent checks agreed over all 1,114,112
Unicode code points at one position, 17,024 single-slot substitutions
across all positions and 53 other inputs including four exceptions.
The two proof transcripts matched across 21 roots, 420 healthy proofs,
1,681 refusals and 44 malformed descriptors with recomputed roots.
The maximum-depth proof also passed. Paired audit logs were identical
over 195 synthetic cases under projectors 2 through 4, with two valid
controls and 63 refusals per projector.

The study matched source, answer, report and ordered input digests
within each fixture. Each first read performed one audit, decoded
every event and made respectively 5, 5 and 519 independent full map
builds. Timing inputs were healthy built-in strings. Malformed inputs
were checked separately. No hash bytes or retained history changed.

## Validation and continuity

- [Parent #99](https://github.com/axendo79/ProjectNyx/pull/99) at `e723d4fe5df95e24ae19c9f97fe2894e74b2c313`.
  [Implementation](https://github.com/axendo79/ProjectNyx/commit/5445f194ba7d4882c91edb82e8e49258f19a70fc) on `codex/assignment-066`.
  [Draft review](https://github.com/axendo79/ProjectNyx/pulls?q=is%3Apr+head%3Acodex%2Fassignment-066).
- Cloud Linux with CPython 3.14.2, SQLite 3.50.4 and pytest 9.2.0.
  Focused checks recorded 181 passed, 8 skipped in 11.71s. Full
  `python -B -m pytest -q -rs` recorded 3752 passed, 9 skipped in 669.67s (0:11:09).
  One legacy recovery, four representation, two lineage and two legacy
  checkpoint cases remained skipped. The cumulative validation checkout at [044 review](https://github.com/axendo79/ProjectNyx/commit/66309c44349bd9a31df7af3af04bc32c38f2bc14) plus
  the portability fix and ordered implementation patches had identical source and tests.
  Its 44 differences were documentation and measurement files.
  The fresh branch check recorded 1519 passed, 8 skipped in 146.71s (0:02:26)
- `python -B scripts/check_docs.py --fix-none --quiet` reported zero
  failures with 80 baseline items and 102 design items unchecked before
  implementation commit. Normal repository hooks apply.
- Worktree `/workspace/ProjectNyx-066`, common Git directory
  `/workspace/ProjectNyx/.git`. The Cloud ledger, checksums, patch,
  full-history bundle and validation logs are in `/workspace/work/resume`
  under `066`. Authority and integration decisions remain separate.
