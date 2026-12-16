# Assignment 050 — Synthetic operations adapter

[Client](../../scripts/operation_memory.py) · [Tests](../../tests/test_operation_memory.py)
· [Pinned public protocol](https://github.com/axendo79/eTPS/blob/28249e352ba43133ed978d85c44fa883210da591/experiments/operations/memory.py#L10-L23)
· [Consumer](https://github.com/axendo79/eTPS/blob/28249e352ba43133ed978d85c44fa883210da591/experiments/operations/memory.py#L85-L115)

## Purpose and limits

This experiment records the fact that a synthetic fixture wrote a
specific input. Run it only with invented test records in a disposable
store. Imported articles, staged documents, private data and assertions
about the world are outside this interface. A verified fixture event
says nothing about the truth, priority or currency of its value. All
revisions, ties, duplicates and contradictions remain visible. The
consumer decides how to use them. No external repository, evaluator,
provider or model is needed or invoked.

The public reference was reviewed at
`28249e352ba43133ed978d85c44fa883210da591`. A trusted caller must pass
the actual record class used by its operations evaluator. A separately
declared data class with identical fields fails an exact type check.
The adapter implements `put(fact)`, `next_session()` and
`lookup(key)`. Lookup returns a built-in tuple of newly constructed
records of that same type in write order. The caller supplies the
class directly in trusted code. There is no dynamic plugin loading.
No success metric, tokenizer, assistance policy or rate is adopted.

The separate [application exchange](https://github.com/axendo79/eTPS/blob/28249e352ba43133ed978d85c44fa883210da591/docs/applications/README.md)
uses an explicit prefix count and distinguishes missing evidence from
an explicit deletion. This client implements only the operations
interface. Equal timestamps cannot supply that prefix count and a Nyx
expiry cannot establish an external deletion. The earlier external
projector 3 smoke manifest does not attest this candidate.

## Exercise

```bash
python -IBS scripts/operation_memory.py --projector-version 3
python -IBS scripts/operation_memory.py --projector-version 4
python -B -m pytest -q tests/test_operation_memory.py
```

The first full gate reported 3,336 passes, nine skips and one failure.
The draft command used the legacy projector option. The corrected
interface requires exactly one explicit forward version under ADR 0032.
The legacy alias, repetitions and missing selectors are refused.
The repository selector checks and allowlists are unchanged.

Each CLI run writes four invented inputs and reopens the client twice
in one process. It checks that each fresh session recovers the same two
relevant records. Output includes only the projector, operation counts
and fixture check result. An in-process example using the local example
class follows.

```python
from scripts.operation_memory import Example, Operations
with Operations(Example, projector_version='4') as memory:
    memory.put(Example('tray', 'orange', 1))
    memory.put(Example('tray', 'green', 2))
    memory.next_session()
    assert memory.lookup('tray') == (
        Example('tray', 'orange', 1), Example('tray', 'green', 2))
    assert len(memory.references('tray')) == 2
```

## Integrity and failure handling

The adapter creates its own new temporary root. Explicit projector
3 or 4 is required. Each key gets a deterministic exact mention and
each input a separate observation with a new occurrence ID. A synthetic
occurrence clock orders requests. The ordinary writer supplies its
recording times. Each submission checks the assigned envelope, payload,
prior digest, publication positions and identity. A fresh verified event
read must match the reply. The writer's false redaction flag may read
back as integer zero. Other representations refuse.

A session transition closes the previous handle and checks the reopened
store against a parent-held prefix. No records are served from that
receipt table. A lookup uses full verification and exact history,
checks response completeness, types and byte counts, and binds each
candidate to its expected digest and support event. `references`
returns copies of the parent-held receipts only. This table survives
session changes in the same process and is cleared on exit. Independent
cross-process recovery requires separate custody of the expected
receipts. A failed transition or ambiguous write disqualifies this
trial. Start a fresh disposable run. There is no kernel retry change.

Inputs require exact strings up to 4,096 UTF-8 bytes each and a
non-Boolean integer revision of at most 128 magnitude bits. The trial
allows up to 2,048 events counting first mentions. History lookup
requires all requested rows to fit 8 MiB of evidence. Heavy escaping can
exceed that limit before the event ceiling. One maximally escaped trial
row occupied 58,166 bytes. No claim is made about large-run feasibility.

## Evidence

Independent checks on both projectors preserved the supplied class,
input multiplicity, exact Unicode forms, tied and lower revisions and
session attribution. Early probes exposed failed session transitions
that allowed an old handle to be reopened and malformed numeric fields
that compared equal to integers. Revised tests refuse these and lost
replies. Independent per-projector probes rejected 11 malformed reads,
15 altered writes and 12 changed event readbacks. Twenty damaged
derived-store copies failed while source hashes and Layer A stayed
unchanged. The external evaluator was not run. These are public
development checks only.

## Validation and continuity

- [Parent #83](https://github.com/axendo79/ProjectNyx/pull/83) at `3cb9232675b36b15af0629ff15254e8d702e9611`.
  [Implementation](https://github.com/axendo79/ProjectNyx/commit/204cd221afc857a58d8e3e7be10397b0e1349a82) on `codex/assignment-050`.
  [Draft review](https://github.com/axendo79/ProjectNyx/pulls?q=is%3Apr+head%3Acodex%2Fassignment-050).
- Cloud Linux with CPython 3.14.2, SQLite 3.50.4 and pytest 9.2.0.
  Focused checks recorded 313 passed in 14.33s. Full
  `python -B -m pytest -q -rs` recorded 3342 passed, 9 skipped in 557.94s (0:09:17).
  One legacy recovery, four representation, two lineage and two legacy
  checkpoint cases remained skipped. The cumulative validation checkout at [044 review](https://github.com/axendo79/ProjectNyx/commit/66309c44349bd9a31df7af3af04bc32c38f2bc14) plus
  the portability fix and ordered implementation patches had identical source and tests.
  Its 16 differences were documentation and measurement files.
  The fresh branch check recorded 357 passed in 22.71s
- `python -B scripts/check_docs.py --fix-none --quiet` reported zero
  failures with 80 baseline items and 102 design items unchecked before
  implementation commit. Normal repository hooks apply.
- Worktree `/workspace/ProjectNyx-050`, common Git directory
  `/workspace/ProjectNyx/.git`. The Cloud ledger, checksums, patch,
  full-history bundle and validation logs are in `/workspace/work/resume`
  under `050`. Authority and integration decisions remain separate.
