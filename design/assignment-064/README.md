# Persistent workers under a paired read schedule

[Probe](../../scripts/probe_residency.py) · [Regressions](../../tests/test_probe_residency.py)
· [Raw samples](samples.jsonl) · [Repeat and summarize](REPRODUCE.md)

## What was measured

Two isolated compact homes run independent read-only stdio sessions,
one projector 3 and one projector 4. Each session keeps its process
alive across four rounds of live recall, historical recall at event 4,
a miss and a three-query batch. A cross-agent request must then be
denied and a final live request must match. There is no model call,
listener or shared writer. The script creates only synthetic homes.

```sh
python -IBS scripts/probe_residency.py --events 30 --cycles 4
```

Choose 10, 30 or 64 events per home and 1, 4 or 8 cycles. These
experimental profiles bound the generated work. One worker pair
is driven serially and one in synchronized rounds. Separate process
pairs repeat both schedules with allocation tracing. No forced
collection occurs between calls. Each worker samples at the next
input read following a flushed reply. A previous reply and request
can still be referenced at this point. A process watchdog and reply
limits bound the trial. On Linux the probe reads its own process
status. Unavailable resident memory counters are null.

The grader checks the complete response, including identities, selected
position and hash, scope, counts, disclosures, corrected and expired
rows, provenance, exact serialized evidence and denial. The output
contains counters, task labels and aggregate response digests. It
excludes raw text, actor names, store paths and keys. These synthetic
digests are for comparisons within a run environment. Do not reuse
this protocol for logging real histories without a privacy review.

## Resident and traced memory

Three revisions used the same driver and schedules. [044](https://github.com/axendo79/ProjectNyx/commit/d9f1e4cc7e2ae1f4c0aea6d8fcf03873fcb79081)
is the earlier verifier. [045](https://github.com/axendo79/ProjectNyx/commit/56ac695c64d62654f405bbd278aeea9637401f91)
released recursive root reconstruction state. 064 includes later
replay and integrity corrections. Only the verifier differed between
the 044 and 045 measured source manifests.

Paired runs are summarized by the median of the two workers. Overlap
counts the 16 rounds whose parent send-to-reply intervals overlapped.
RSS and process high-water mark come from the untraced run after
request 16. Traced live bytes are from that same boundary in the
traced run. Peak is each traced worker's largest per-request peak over
the first 16 slots, then the median across the pair. Collections are
the untraced increase from ready to request 16.

| Events per home | Revision | Overlap | RSS MiB | High-water MiB | Live KiB | Peak KiB | Collections |
| --- | --- | --- | --- | --- | --- | --- | --- |
| 10 | 044 | 16 | 22.65 | 22.65 | 910.17 | 1390.05 | 3.00 |
| 10 | 045 | 16 | 22.43 | 22.43 | 868.56 | 1180.91 | 0.00 |
| 10 | 064 | 16 | 22.85 | 22.85 | 867.70 | 1180.02 | 0.00 |
| 30 | 044 | 16 | 23.65 | 23.65 | 1006.70 | 2225.34 | 14.00 |
| 30 | 045 | 16 | 23.34 | 23.34 | 892.53 | 2067.36 | 16.00 |
| 30 | 064 | 16 | 23.73 | 23.73 | 893.81 | 2068.37 | 16.00 |
| 64 | 044 | 16 | 25.69 | 25.69 | 1648.78 | 4443.53 | 39.00 |
| 64 | 045 | 16 | 25.69 | 25.69 | 984.96 | 3849.12 | 24.00 |
| 64 | 064 | 16 | 26.10 | 26.10 | 985.15 | 3849.93 | 24.00 |

At 64 events the earlier lifetime correction showed lower traced
allocation in this sample. Both 044 and 045 reached 25.69 MiB RSS.
064 began about 0.4 MiB higher at readiness. Its larger final RSS
difference was already present at startup. The final 044 live value
is sensitive to when cyclic collection ran. Across boundaries 4, 8,
12 and 16 it was 1,059, 1,066, 1,070 and 1,649 KiB. There is no
evidence here of steady-state resident savings, saturation or a leak.

## 064 timing and storage

Each row pools 32 untraced calls across the two processes including
eight batches counted as single requests. CPU is the median process
time between adjacent worker samples. It includes instrumentation
after the previous boundary. Wall time runs from the parent writing
the request through reading the response line. It excludes startup
and reading the next sample. First wall uses only the first live
read per worker. Database bytes cover both checkpointed main files.
Context totals cover evidence UTF-8 bytes from the 32 calls.

| Events per home | Schedule | Database bytes | Context bytes | CPU ms | Wall ms | First wall ms |
| --- | --- | --- | --- | --- | --- | --- |
| 10 | serial | 696320 | 47240 | 18.28 | 18.77 | 29.94 |
| 10 | paired | 696320 | 47240 | 20.27 | 41.49 | 67.27 |
| 30 | serial | 1179648 | 47240 | 41.20 | 46.83 | 54.84 |
| 30 | paired | 1179648 | 47240 | 41.86 | 54.59 | 122.70 |
| 64 | serial | 2211840 | 47240 | 88.63 | 102.24 | 124.71 |
| 64 | paired | 2211840 | 47240 | 86.96 | 100.34 | 142.06 |

All nine profiles produced identical response digests across revisions
at each size. There were 72 worker processes, 1,368 sampled boundaries
and 1,296 verified replies, including 72 expected denials and 72 final
live checks. Paired latency varied relative to serial latency. Overlap
does not establish simultaneous CPU execution or higher throughput.
The shared Cloud host also ran other tests. These observations have
no device, deployment or service-level interpretation.

## Verification

The preliminary grader accepted 124 out of 378 intentionally altered
replies and allowed extra diagnostics through. That run was retained
outside the measured set. Eleven new regressions exposed type, field
and attribution issues. All 18 tests passed after closing the metric
fields and comparing whole replies. All nine profiles were rerun.

Independent review rejected all 378 altered replies and 216 malformed
metric samples with the revised driver. It covered ten CRLF variants,
eight worker cleanup cases and eight platform simulations. All 15
table rows were recomputed from the final samples. Actual platform
testing here was Linux only. Real hardware trials and longer saturation
tests remain separate.

## Validation and continuity

- [Parent #97](https://github.com/axendo79/ProjectNyx/pull/97) at `add76d6d806473dfbdb3c862a50ec7d4e6f7ebfe`.
  [Implementation](https://github.com/axendo79/ProjectNyx/commit/ccd08750ecd94c32a9acea88fe1e27ed4395a5d5) on `codex/assignment-064`.
  [Draft review](https://github.com/axendo79/ProjectNyx/pulls?q=is%3Apr+head%3Acodex%2Fassignment-064).
- Cloud Linux with CPython 3.14.2, SQLite 3.50.4 and pytest 9.2.0.
  Focused checks recorded 153 passed in 56.50s. Full
  `python -B -m pytest -q -rs` recorded 3705 passed, 9 skipped in 651.79s (0:10:51).
  One legacy recovery, four representation, two lineage and two legacy
  checkpoint cases remained skipped. The cumulative validation checkout at [044 review](https://github.com/axendo79/ProjectNyx/commit/66309c44349bd9a31df7af3af04bc32c38f2bc14) plus
  the portability fix and ordered implementation patches had identical source and tests.
  Its 40 differences were documentation and measurement files.
  The fresh branch check recorded 1386 passed, 8 skipped in 114.60s (0:01:54)
- `python -B scripts/check_docs.py --fix-none --quiet` reported zero
  failures with 80 baseline items and 102 design items unchecked before
  implementation commit. Normal repository hooks apply.
- Worktree `/workspace/ProjectNyx-064`, common Git directory
  `/workspace/ProjectNyx/.git`. The Cloud ledger, checksums, patch,
  full-history bundle and validation logs are in `/workspace/work/resume`
  under `064`. Authority and integration decisions remain separate.
