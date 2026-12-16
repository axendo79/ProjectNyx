# Reuse a structural walk inside one retained-header audit

A historical claim can appear unchanged in many successive headers.
One 128-event synthetic audit visited 16,766 members backed by 256
decoded objects. **A key is insufficient to identify an unchanged
record.** In each of two 16-event transition histories, fourteen
keys had different reference sequences at different positions.

The [verifier](../../scripts/verify_store.py) now retains a short
sequence of structural event IDs for the identical decoded dictionary
while checking one set of retained headers. It keeps the owner and
checks object identity on lookup. The tree inventory holds the original
objects for that walk. It never shares the table with replay, top-level
projection checks, other audits or other connections.

- Record only fully consumed walks of up to eight ordinary strings of
  at most 256 characters each, for at most 512 owners. The bounds
  govern reuse only. Other records still yield every reference.
- Every occurrence still performs the membership check with the
  original location, duplicates and ordering. Malformed values reach
  the same checks. Never derive references from arbitrary source,
  text, payload or value fields.
- No validation decisions, canonical hash results or reconstructed
  root results are stored by this change. Independent replay and all
  historical reconstruction remain in place.

## Repeat

Use the [existing probe](../../scripts/probe_reference_walk.py) in
clean copies of the parent and implementation. Its wrapper now forwards
the optional traversal argument and retains the ordered outer yield
count. The [original digest guard](../../tests/test_reference_walk.py)
is unchanged.

    python -IBS scripts/probe_reference_walk.py --sizes 32 128 --repeat 3
    python -B -m pytest -q tests/test_header_references.py tests/test_reference_walk.py tests/test_verify_store.py

Compare the [parent](before.jsonl) and [revision](after.jsonl) by
shape and event count. Check ordered reference and full report hashes
before comparing costs. Each case includes an instrumented audit and
three uninstrumented repeats. The 32-event runs began with the parent,
the 128-event runs with the revision. Times are median CPU milliseconds
on shared Cloud Linux with other tests active.

| Events and shape | Walker calls before / after | References both | CPU before / after |
| --- | ---: | ---: | ---: |
| 32 concentrated | 5,814 / 1,691 | 3,513 | 72.65 / 78.58 |
| 32 spread | 1,830 / 917 | 1,113 | 33.39 / 41.39 |
| 32 transitions | 5,814 / 1,901 | 4,038 | 99.25 / 100.05 |
| 128 concentrated | 84,726 / 19,067 | 50,937 | 1,180.55 / 925.72 |
| 128 spread | 7,501 / 3,717 | 4,562 | 184.52 / 164.65 |
| 128 transitions | 84,726 / 19,949 | 59,190 | 1,161.08 / 1,155.37 |

All six call counts fell. All three smaller CPU medians rose. These
runs establish a reduction in repeated traversal for those fixtures.
They do not establish a general latency improvement or linear scaling.

## Equivalence and lifetime

The first prototype inserted an additional generator frame. One
deeply nested historical member that previously reported three
failures instead triggered a recursion error. The
[regression](../../tests/test_header_references.py) reproduced the
changed boundary. The revision accumulates references inside the
existing traversal frame. All 102 independent depth comparisons then
matched, including 40 cases where both versions reached the inherited
Python recursion limit. These extreme inputs remain a limitation.
Earlier trial logs are retained separately. Only the revised source
and measurements are used for this candidate.

An independent comparison of 59 audit pairs included 16 with pending
events and 24 with damaged derived copies. All report bytes and ordered
sequences agreed across 79,510 checks, 59 unchecked findings, 3,585
full root builds, 16,240 leaf digests and 12,655 branch digests. There
were 780 missing-reference diagnostics. Another 2,048 generated records
preserved all 4,165 reference occurrences.

With cyclic collection disabled, both normal and interrupted paths
released 531 of 531 tracked objects. On 4,096 prebuilt inputs the
table held at most 512 owners and 4,096 references. Traced live
allocation was 125,600 bytes at 512 and 126,368 bytes at 4,096,
including the probe's bookkeeping. This is additional temporary memory.
The bound does not apply to the rest of verification.

## Validation and continuity

- [Parent #103](https://github.com/axendo79/ProjectNyx/pull/103) at `99a84bc4e512f16ce9e70c5a0b07b223ee98ea98`.
  [Implementation](https://github.com/axendo79/ProjectNyx/commit/aa9edc3929ff66ab641f85079966ff820b585ff1) on `codex/assignment-070`.
  [Draft review](https://github.com/axendo79/ProjectNyx/pulls?q=is%3Apr+head%3Acodex%2Fassignment-070).
- Cloud Linux with CPython 3.14.2, SQLite 3.50.4 and pytest 9.2.0.
  Focused checks recorded 192 passed, 8 skipped in 15.92s. Full
  `python -B -m pytest -q -rs` recorded 3816 passed, 9 skipped in 592.97s (0:09:52).
  One legacy recovery, four representation, two lineage and two legacy
  checkpoint cases remained skipped. The cumulative validation checkout at [044 review](https://github.com/axendo79/ProjectNyx/commit/66309c44349bd9a31df7af3af04bc32c38f2bc14) plus
  the portability fix and ordered implementation patches had identical source and tests.
  Its 55 differences were documentation and measurement files.
  The fresh branch check recorded 1596 passed, 8 skipped in 117.03s (0:01:57)
- `python -B scripts/check_docs.py --fix-none --quiet` reported zero
  failures with 80 baseline items and 102 design items unchecked before
  implementation commit. Normal repository hooks apply.
- Worktree `/workspace/ProjectNyx-070`, common Git directory
  `/workspace/ProjectNyx/.git`. The Cloud ledger, checksums, patch,
  full-history bundle and validation logs are in `/workspace/work/resume`
  under `070`. Authority and integration decisions remain separate.
