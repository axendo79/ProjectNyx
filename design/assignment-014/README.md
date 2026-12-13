# Assignment 014 — Inspect an uncertain write without resubmitting it

[Operator example](../../examples/local/README.md#inspect-a-missing-write-reply)
· [Local checker](../../scripts/local_check.py) · [Tests](../../tests/test_local_receipts.py)

A client timeout does not say whether an append committed. Even an
oversized reply can follow a successful write. Keep the original frame
before sending it. Inspect that same frame on the trusted synthetic host.
This check never sends the request to a writer, issues new IDs, appends,
advances publication or adopts a backup. No listener is needed.

## What a match means

Authorization uses the agent's write capability. Operator and reader
keys do not grant this check. Enrollment, key inventory, projector,
session and input limits apply. The checker uses the existing preparation
and retry semantics. Projector 3 compares a recorded event found by its
idempotency key. Projector 4 uses strict submission lookup. Both compare
the original semantic contents and report conflicts without displaying
the stored request. Preserve the entire original frame including spelling
and attribution. Do not reconstruct a request from an answer.

A single read transaction covers the full independent audit, source
attribution, publication anchor and ordered per-entry comparisons.
The response contains positions and hashes for matches. An entry can be
committed but pending publication. An unrelated pending tail also prevents
an overall OK. Duplicate entries can refer to one retained event. There
is no proof of which transmission reached a writer, how many retries
occurred or whether a concurrent writer committed after the snapshot.
This host-local diagnostic cannot authenticate a backup on its own.
Results inherit all reported audit limits. A damaged derived index can
block diagnosis even when the existing exact receipt retry still works.

## Checks

Run `python -B -m pytest -q tests/test_local_receipts.py`. The tests
create disposable stores and exercise lost replies, repeated submissions,
a committed prefix with interrupted publication, explicit recovery,
unaltered hashes, wrong IDs, changed request contents and corrupted
copies. No automatic retry or background recovery is introduced.

Independent review covered both projectors, crossed ID and key matches,
strict whitespace, four role refusals per projector, malformed frames,
twelve damaged copies per projector and a simultaneous advancing
publication. The original read stayed on one snapshot. Four synthetic
layout and mention damage cases first escaped the client with low-level
exceptions. After correcting the client the same four cases exposed a
second reporting defect in the standalone checks. Each wrapper now
reports a failure on these shapes. Local CLI output is redacted and both
standalone verifiers still reject the damaged histories.

## Offline package check

Two builds at the implementation commit produced identical 44-entry
archives of 413,044 bytes. The independent checker inspected the archive
and verified the extracted inventory before and after the installed smoke
test on both projectors. The [operator example](../../examples/local/README.md)
ran under Python with isolation, bytecode writes disabled and site imports
disabled. Both retained hashes and positions matched. This exercise used
a trusted build and disposable stores on the same Cloud Linux host.

- Commit `c8fa77c6ca6440e6765dd99881aae972c6080d6c`
- Archive SHA-256 `ea83873adadf481f3218a1d20c0d2da9b131240510497c664a84a11566b71b5e`
- Checker SHA-256 `1de65af0c67c74dfd5a033bb122bbb07f6182493b5f8c1682b692ed3fa4620f5`

## Validation and continuity

- `codex/assignment-014` in `/workspace/ProjectNyx-014` shares
  `/workspace/ProjectNyx/.git`. Parent [PR 47](https://github.com/axendo79/ProjectNyx/pull/47)
  at `c63da8ea893d56b33a2b72443a7e418fe50f0f4a`. [Implementation](https://github.com/axendo79/ProjectNyx/commit/c8fa77c6ca6440e6765dd99881aae972c6080d6c) and
  [review status](https://github.com/axendo79/ProjectNyx/pulls?q=is%3Apr+head%3Acodex%2Fassignment-014).
  Cloud logs, patch, Git bundle and checksums are under `/workspace/nyx014`.
- Cloud Linux, Python 3.14.2, SQLite 3.50.4 and pytest 9.2.0.
  `python -B -m pytest -q -rs` passed 2,856 tests in 900.15 seconds.
  The same nine skips as the 2,842-pass parent covered one legacy
  recovery case, four representation cases, two lineage cases and two
  legacy checkpoint cases. The cumulative gate matched all source and tests. Seven parent documentation and sample files differed.
- The related client, service, recovery, receipt and verification tests passed 168 with eight existing verifier skips.
  `python -B scripts/check_docs.py --fix-none --quiet` reported zero failures with 80 unchecked baseline and 102 unchecked design items.
  The normal repository hook checked each staged change. Earlier
  authority and integration checkpoints remain separate.
