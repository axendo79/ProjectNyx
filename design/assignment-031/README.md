# Assignment 031 — Lose a service process during an ordered batch

[Subprocess tests](../../tests/test_local_crash_recovery.py) ·
[Inspect the saved request](../../examples/local/README.md#inspect-a-missing-write-reply)
· [Compare replies](../../examples/local/RECOVERY.md#compare-replies-across-sessions)

## Reproduce

Run `python -B -m pytest -q tests/test_local_crash_recovery.py` from a
test checkout. The parent creates an isolated home for two synthetic
agents. A morning session publishes a label. In the evening a separate
standard I/O process authenticates and starts a batch with a reading,
a disagreement, a correction and an expiry. Projector 4 uses raw JSON
with extra leading spaces. The parent keeps the exact submission.

Python instrumentation exists only in the test child. The normal service
uses its ordinary initialization, locks, writer and transactions. The
child exits immediately with code 79 at the selected boundary, without
returning any bytes. A wrong transaction state gives a different exit.
No test switch or kill mechanism is installed in the service.

## Results

Both projectors gave these positions after the child died. The morning
label counts toward the tip. The four entries describe the evening
request in order.

| Exit point | Tip | Published | Reading | Other | Correction | Expiry |
| --- | ---: | ---: | --- | --- | --- | --- |
| Before correction payload insert | 3 | 3 | published | published | absent | absent |
| After correction append commit | 4 | 3 | published | published | pending | absent |
| Before correction relation insert | 4 | 3 | published | published | pending | absent |
| After correction publication | 4 | 4 | published | published | published | absent |
| After serializing successful response | 5 | 5 | published | published | published | published |

A missing reply alone cannot distinguish these outcomes. With a pending
correction the published view still showed two live candidates. It
reported `stale` and an incomplete answer. With the correction published
the old reading was corrected and its replacement live. Only the fifth
case had the expiry.

## Recovery checks

1. Inspect the original frame before opening any new writer. Deny a read
   key, another agent's writer key and a changed session's claim to the
   same events. Confirm that the old service and database writer locks
   are available without taking a database write connection.
2. Back up and restore by digest to a separate new home. Recheck the
   entire frame and open a third session in a new reader process. Check
   each candidate, ending, support hash, reference, writing session and
   position against that selected prefix.
3. On the **copy only**, retry just the known committed entries. Require
   the same hashes and no change to publication. Compare those receipts
   together with the morning receipt. Recover explicitly and repeat
   the independent checks. Require a fresh read and full coverage of
   the known commits. The original request must still flag any absent
   suffix even if all known commits are now published. The test never
   submits an absent event.
4. Verify the original still reports the initial exact receipt result.

An independent challenge sampled all five points across projectors 3
and 4. During the append it observed four event rows and three payloads
inside the dying transaction. During publication the same connection
saw progress four and discovery position three. The surviving reader
observed only position three in both cases. It also verified fresh
readers and release of the former owner locks.

This covers process exit on a functioning Cloud Linux filesystem.
Device power loss, faulty storage, application custody of the original
bytes, external concurrent writes and admission of a missing suffix
remain separate concerns. No automatic replay policy is proposed.

## Validation and continuity

- `codex/assignment-031` in `/workspace/ProjectNyx-031` shares
  `/workspace/ProjectNyx/.git`. Parent [PR 64](https://github.com/axendo79/ProjectNyx/pull/64)
  at `17228327a70063be114c1619e35bec64bd2a5145`. [Implementation](https://github.com/axendo79/ProjectNyx/commit/41875cc8ead0e550d1be1e9f020da091e0c60be6) and
  [review status](https://github.com/axendo79/ProjectNyx/pulls?q=is%3Apr+head%3Acodex%2Fassignment-031).
  Cloud logs, patch, Git bundle and checksums are under `/workspace/nyx031`.
- Cloud Linux, Python 3.14.2, SQLite 3.50.4 and pytest 9.2.0.
  `python -B -m pytest -q -rs` passed 3,006 tests in 1238.69 seconds.
  The same nine skips as the 2,996-pass parent covered one legacy
  recovery case, four representation cases, two lineage cases and two
  legacy checkpoint cases. Source and tests matched the corrected cumulative validation checkout. Thirteen earlier documentation and measurement files differed.
- 36 focused tests passed before tightening the boundary checks. The final ten process-exit cases passed again. The first cumulative run inherited the [029 parser issue](../assignment-029/README.md). The selector guard passed after correction and the full suite ran again.
  `python -B scripts/check_docs.py --fix-none --quiet` reported zero failures with 80 unchecked baseline and 102 unchecked design items.
  The normal repository hook checked each staged change. Earlier
  authority and integration checkpoints remain separate.
