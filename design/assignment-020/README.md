# Assignment 020 — Measure a reply before discarding it

[Wire functions](../../scripts/local_transport.py) · [Boundary checks](../../tests/test_response_budget.py)
· [Measurements](measurements.jsonl) · [Recovery guidance](../assignment-016/README.md)

## Problem

An output limit did not prevent large temporary buffers. A standard
profile batch of twelve retries repeated an earlier large event ID
24 times in its publication metadata. ASCII escaping expanded a
4,061-byte request to a 2,249,248-byte proposed reply. The old response
path built the entire string and an ASCII byte copy before returning
a 58-byte limit message. This could happen after a commit.

The new check accounts for delimiters and compact separators, walks
plain service containers including the session dictionary, and counts
escaped text in slices of at most 4,096 code points with the standard
library's ASCII string encoder. It checks numeric serialization even
after exhausting the allowance. Encoding exceptions, unexpected key
types and excessive recursion delegate to the existing encoder. Admitted
replies still use that encoder and its final exact size check. The
fallback retains status, request retention and an available interruption
index. It does not send a partial result. No change to the wire protocol,
limits, authorization, transactions or retry rules.

## Reproduce and compare

Run `python -B -m pytest -q tests/test_response_budget.py tests/test_local_receipts.py tests/test_local_service.py`.
For a short independent allocation check, run the following from both
checkouts with the project interpreter. It measures just the response,
excluding the previously constructed value and any database work.

```python
import gc
import tracemalloc
from scripts import local_transport as wire

reply = dict(status="ok", value="🌊" * 93000)
gc.collect()
tracemalloc.start()
code, body = wire.response(reply)
peak = tracemalloc.get_traced_memory()[1]
tracemalloc.stop()
assert code == 413 and len(body) == 58
print(peak)
```

For the store-backed cases use an enrolled standard-profile observer,
session `first` and the synthetic `label`, `reading` and `other` submissions.
Use the fixed writer test clock `2026-11-01T12:01:00Z`. Measure a reading
retry and live North tank recall. Add a separate constitutive mention
with a 15,500-character repeated `é` event ID. Replay the first three
entries four times as one batch. For the sessions case add five more
mentions with unique, equally long IDs. That case measures a single
session listing with six large IDs. The label `six-sessions` in the raw
measurements refers to those six oversized identifiers.

The table gives the proposed ASCII bytes, peak traced Python bytes
during response construction, and median process CPU microseconds per
reply over five alternating samples. Raw repetitions and times appear
in the measurement file. Inputs and replies are synthetic. Times are
sensitive to host load. Whole-service peak memory includes allocations
already made during dispatch, especially the full verification of reads.

| Case | Proposed | Prior peak | Trial peak | Prior CPU | Trial CPU |
| --- | ---: | ---: | ---: | ---: | ---: |
| One retry, 3 | 1506 | 3818 | 4294 | 11.13 | 48.01 |
| Recall, 3 | 1569 | 4084 | 4572 | 11.83 | 42.66 |
| Large admitted, 3 | 373366 | 747510 | 748078 | 749.21 | 1260.23 |
| Twelve retries, 3 | 2249248 | 4499302 | 29868 | 4344.88 | 929.61 |
| Session listing, 3 | 558483 | 1117936 | 29532 | 812.41 | 708.51 |
| One retry, 4 | 1506 | 3790 | 4294 | 11.83 | 47.32 |
| Recall, 4 | 1569 | 4084 | 4572 | 10.44 | 39.24 |
| Large admitted, 4 | 373366 | 747510 | 748078 | 524.67 | 1049.09 |
| Twelve retries, 4 | 2249248 | 4499302 | 29868 | 5642.57 | 980.94 |
| Session listing, 4 | 558483 | 1117936 | 29532 | 847.30 | 740.73 |
| One escaped value | 1116026 | 2512371 | 66151 | 1349.04 | 601.35 |

The smaller accepted replies cost more CPU and slightly more peak
allocation. The benefit is specific to avoiding large discarded buffers.
The original Python result, database work and transport buffering still
require separate resource limits. No whole-process memory bound follows.

## Review

Ten initial tests exposed complete oversized serialization. Three further
regressions reproduced a session dictionary bypass, non-text key handling
and loss of numeric error notes. All fourteen focused checks passed
after correction. An independent differential harness covered mixed
Unicode, escaping, deep containers, cycles, malformed tails, all five
status codes, repeated references, exact boundaries and fallback fields.
The final rerun compared all 276 cases with the earlier transport,
including exception types, messages and Python serialization notes.
No differences were observed.

## Validation and continuity

- `codex/assignment-020` in `/workspace/ProjectNyx-020` shares
  `/workspace/ProjectNyx/.git`. Parent [PR 53](https://github.com/axendo79/ProjectNyx/pull/53)
  at `e9fcc2a0fee1ff2a3ac7e78e2acd57f28736e95b`. [Implementation](https://github.com/axendo79/ProjectNyx/commit/be9ceeb5f0180d2f40999b8ad8fc1b33fb00a5b3) and
  [review status](https://github.com/axendo79/ProjectNyx/pulls?q=is%3Apr+head%3Acodex%2Fassignment-020).
  Cloud logs, patch, Git bundle and checksums are under `/workspace/nyx020`.
- Cloud Linux, Python 3.14.2, SQLite 3.50.4 and pytest 9.2.0.
  `python -B -m pytest -q -rs` passed 2,919 tests in 862.44 seconds.
  The same nine skips as the 2,905-pass parent covered one legacy
  recovery case, four representation cases, two lineage cases and two
  legacy checkpoint cases. Source and tests matched the cumulative validation checkout. Fourteen earlier documentation and measurement files differed.
- The related suite passed 53 checks before the final adjustment to preserve exception notes. The 14 focused checks passed on the final implementation.
  `python -B scripts/check_docs.py --fix-none --quiet` reported zero failures with 80 unchecked baseline and 102 unchecked design items.
  The normal repository hook checked each staged change. Earlier
  authority and integration checkpoints remain separate.
