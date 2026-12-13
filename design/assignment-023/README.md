# Assignment 023 — Measure and reduce empty reference scans

[Tests](../../tests/test_reference_walk.py) · [Probe](../../scripts/probe_reference_walk.py)
· [Before](parent.jsonl) · [After](current.jsonl)

## What changed

In a synthetic 128-event history concentrated on one belief, the verifier
called its reference walker 322,143 times. Of those, 237,418 calls received
scalar values. The top-level belief index entry is itself a string. Its
check remains. The 237,417 recursive calls on scalar data could never
produce any reference. Restricting generic descent to dictionaries and
lists removed those calls.

The walker still checks explicitly named fields first. A malformed
`event_id` or an invalid member of `supporting_events` must reach the
validator, including null, objects and lists. A non-list in the plural
fields still follows ordinary traversal. Arbitrary user data in value,
current value, payload, source and text stays excluded. Ordering, duplicate
citations, diagnostics and full header and retained node checks remain
unchanged. There is no cross-record or cross-audit state.

## Reproduction

Use the [same fixture shapes](../assignment-012/README.md). In two fresh
checkouts at the parent and implementation commits, copy only
`scripts/probe_reference_walk.py` from the latter into the former.
Run the following in each with the same interpreter.

```sh
python -IB scripts/probe_reference_walk.py --sizes 32 64 128 --repeat 4
python -B -m pytest -q -rs tests/test_full_map_audit.py tests/test_verify_store.py tests/test_audit_retention.py
```

One instrumented audit records every call including the initial record
and every ID passed to the caller in order. The ID digest covers canonical
JSON lines with LF endings. Report digests omit only the temporary path.
The four timed audits run without instrumentation. Check the ordered IDs,
counts, report hashes and number of non-scalar calls before comparing time.

| Events | Shape | Before calls | After calls | Remaining scalars | ID occurrences | Before CPU ms | After CPU ms |
| ---: | --- | ---: | ---: | ---: | ---: | ---: | ---: |
| 32 | concentrated | 22143 | 5814 | 1 | 3513 | 110.9 | 272.9 |
| 32 | spread | 7017 | 1830 | 7 | 1113 | 74.4 | 52.2 |
| 32 | transitions | 22701 | 5814 | 1 | 4038 | 230.3 | 199.0 |
| 64 | concentrated | 83231 | 21878 | 1 | 13177 | 489.2 | 601.7 |
| 64 | spread | 14219 | 3710 | 13 | 2257 | 132.5 | 152.4 |
| 64 | transitions | 85373 | 21878 | 1 | 15254 | 718.8 | 441.1 |
| 128 | concentrated | 322143 | 84726 | 1 | 50937 | 1814.2 | 1410.7 |
| 128 | spread | 28743 | 7501 | 26 | 4562 | 240.4 | 230.9 |
| 128 | transitions | 330525 | 84726 | 1 | 59190 | 2232.8 | 1949.5 |

All nine pairs had the same ordered ID and report hashes, reference counts
and non-scalar visit counts. Times are medians of whole-audit CPU samples
on a shared Cloud host. Three medians increased, including both smaller
concentrated cases. All 128-event medians decreased. These separate runs
do not isolate timing noise or establish a general speed improvement.
Independent profiling still placed most concentrated-history CPU in
full map reconstruction. Canonical encoding and SHA computation continue
for all members. No serializer or digest shortcut was introduced.

## Independent checks

A compact nested record initially made 13 calls where only six containers
were present. The corrected traversal made six calls and yielded the same
five IDs. The first instrumentation counted only 57 of 150 IDs in a
five-event fixture because child generators were suspended at each nested
yield. The regression now checks all 150 and their ordered hash. The final
probe identifies the outer call before descending. Both measurement sets
were regenerated after this correction.

An independent reviewer compared 146 complete reports including 48 failures
and the sequences of Merkle digests. A separate iterative traversal of
12,000 generated records matched 99,585 references in order and object
identity. Twelve independent comparisons of the corrected probe matched
counts, hashes and complete reports. Eight repeated checks in fresh
interpreters agreed on all non-timing fields. The five-event reference
hash matched under six additional explicit Python hash seeds.

## Validation and continuity

- `codex/assignment-023` in `/workspace/ProjectNyx-023` shares
  `/workspace/ProjectNyx/.git`. Parent [PR 56](https://github.com/axendo79/ProjectNyx/pull/56)
  at `9ead8d4a5a824ce4d66add1c3922f71cebd74aff`. [Implementation](https://github.com/axendo79/ProjectNyx/commit/b0f384af7c36e2772fcb33adeb0949cb66a5919b) and
  [review status](https://github.com/axendo79/ProjectNyx/pulls?q=is%3Apr+head%3Acodex%2Fassignment-023).
  Cloud logs, patch, Git bundle and checksums are under `/workspace/nyx023`.
- Cloud Linux, Python 3.14.2, SQLite 3.50.4 and pytest 9.2.0.
  `python -B -m pytest -q -rs` passed 2,947 tests in 846.37 seconds.
  The same nine skips as the 2,936-pass parent covered one legacy
  recovery case, four representation cases, two lineage cases and two
  legacy checkpoint cases. Source and tests matched the cumulative validation checkout. Fourteen previous documentation and measurement files differed.
- 126 related checks passed with the existing eight verifier skips.
  `python -B scripts/check_docs.py --fix-none --quiet` reported zero failures with 80 unchecked baseline and 102 unchecked design items.
  The normal repository hook checked each staged change. Earlier
  authority and integration checkpoints remain separate.
