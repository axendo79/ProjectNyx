# Share one published snapshot inside a trace

A [live trace](../../scripts/agent_memory.py) used to reopen the same
root inventory for each candidate. In a verified request it now opens
one lazy snapshot on the first uncached ID and releases its loader
before constructing paths. The caller keeps its transaction. No
snapshot is kept between service calls. Empty traces and already
resolved candidates do not open another inventory.

Every new ID still goes through the existing candidate method. The
named [storage checks](../../src/nyx/storage.py) still compare the
exact candidate leaf with its belief membership and validate any
stored ending against the recorded transition. An absent ID remains
missing and the trace remains incomplete. The independent preflight
audit, stale flag, historical replay, attribution and byte limits are
unchanged. There is no change to schema or published positions.

## Direct comparison

[Reproduce](REPRODUCE.md) using synthetic histories. Both projectors
read 32 claims in the same belief or looked up 64 absent IDs. The
second case matters because a small request can cause many separate
searches. Medians below cover five new views per case **after** a
complete independent audit in a pinned transaction. Traced allocation
is a separate call with cyclic collection disabled. Each pair is
before / after.

| Projector and trace | Root inventories | Point node reads | Direct CPU ms | Traced peak bytes |
| --- | ---: | ---: | ---: | ---: |
| 3 present | 32 / 1 | 231 / 64 | 20.454 / 5.321 | 542,212 / 276,273 |
| 4 present | 32 / 1 | 231 / 64 | 21.543 / 5.409 | 546,015 / 276,201 |
| 3 absent | 64 / 1 | 353 / 55 | 26.651 / 3.311 | 500,945 / 109,895 |
| 4 absent | 64 / 1 | 353 / 55 | 29.260 / 3.333 | 508,229 / 109,887 |

All 32 relation checks remained. No lazy loader survived the revised
direct calls. Singleton traces retained seven point reads. Their
measured allocation rose from 31,487 to 33,224 bytes for projector
3 and 31,663 to 33,064 bytes for 4. Empty traces loaded no roots.

## Complete operations

The separate in-process dispatch study included preflight, authorization
and response packing, without sockets or model inference. Each included
one independent verification. At both 36,079 and 524,288 response
bytes, live trace SQL statements counted after that audit fell from
756 to 118 on projector 3 and from 819 to 118 on 4. Historical trace
loaded no materialized point nodes. Mixed batches contain recall
selectors only. Session listings and traces remain separate operations.

End-to-end CPU was mixed. At the output ceiling the three-call median
rose from 139.819 to 203.186 ms on 3 and fell from 161.386 to
158.328 ms on 4. The shared worker ran other suites concurrently.
No general speedup, throughput or device claim follows. Session and
trace replies kept their exact bytes at and just under the limit.
One byte over still returned the existing 413 refusal.

## Independent checks and regressions

    python -B -m pytest -q tests/test_trace_reads.py tests/test_trace_sources.py tests/test_support_review.py

The first eight [regressions](../../tests/test_trace_reads.py)
exposed repeated reads and loader retention. The first attempt passed
these tests but skipped candidate method dispatch. Two existing
ending-target controls failed. Restoring dispatch recovered both.
An interruption between assigning a snapshot and registering cleanup
then left a reference on a direct view. Two more tests reproduced
that failure before registration moved ahead of assignment. A further
CPython trace hook could interrupt the local exception handler setup.
Isolating missing-candidate handling in a helper closed that window
in the measured interpreter.

All 92 paired results matched, including 12 wire responses, 16 direct
traces, 48 interrupted lookups and 16 other controls covering preflight,
pending changes, cutoffs and missing evidence. Ten additional tracing
interruptions on both projectors in total left no loader or snapshot.
Retries agreed with fresh views, savepoints survived and database
hashes matched. These controlled exceptions do not simulate device
power loss.

## Validation and continuity

- [Parent #102](https://github.com/axendo79/ProjectNyx/pull/102) at `1b309a9b7c1b88db779820556449a255845afcfd`.
  [Implementation](https://github.com/axendo79/ProjectNyx/commit/62846ad98dcfe7fbdf21cf1514ff4987ba1f0cab) on `codex/assignment-069`.
  [Draft review](https://github.com/axendo79/ProjectNyx/pulls?q=is%3Apr+head%3Acodex%2Fassignment-069).
- Cloud Linux with CPython 3.14.2, SQLite 3.50.4 and pytest 9.2.0.
  Focused checks recorded 220 passed in 87.36s (0:01:27). Full
  `python -B -m pytest -q -rs` recorded 3805 passed, 9 skipped in 650.56s (0:10:50).
  One legacy recovery, four representation, two lineage and two legacy
  checkpoint cases remained skipped. The cumulative validation checkout at [044 review](https://github.com/axendo79/ProjectNyx/commit/66309c44349bd9a31df7af3af04bc32c38f2bc14) plus
  the portability fix and ordered implementation patches had identical source and tests.
  Its 51 differences were documentation and measurement files.
  The fresh branch check recorded 1572 passed, 8 skipped in 132.37s (0:02:12)
- `python -B scripts/check_docs.py --fix-none --quiet` reported zero
  failures with 80 baseline items and 102 design items unchecked before
  implementation commit. Normal repository hooks apply.
- Worktree `/workspace/ProjectNyx-069`, common Git directory
  `/workspace/ProjectNyx/.git`. The Cloud ledger, checksums, patch,
  full-history bundle and validation logs are in `/workspace/work/resume`
  under `069`. Authority and integration decisions remain separate.
