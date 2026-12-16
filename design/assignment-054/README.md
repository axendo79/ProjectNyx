# Assignment 054 — Reduce repeated source review work

[Reader](../../scripts/intake_review.py) · [Batch](../../scripts/intake_context.py)
· [Boundary tests](../../tests/test_intake_review_cost.py) ·
[Reproduce](REPRODUCE.md) · [Observations](paired.jsonl)

## Why this path

The [049 sample](../assignment-049/README.md) showed a slower batch
at 512 files. An independent order-balanced rerun split three wins
each. The ranking varied. Both paths still constructed 2,048 document
projections for four questions and deep-copied each one. They encoded
almost four million bytes internally for a 7,646-byte answer list.

## Accounting and independence

The reader already encodes every full document to check its size.
Subtract each length from the remaining budget. The report with an
empty document array accounts for both brackets and all other fields.
Each gap between two elements costs one compact ASCII comma. Charging
the remaining envelope and these commas therefore reproduces the
exact final encoded length, including the empty-list case. Keep the
per-hit and declaration checks and count the final delivery separately.

The first appearance of each digest and extension owns its projection.
Only subsequent occurrences need copies of the nested fields. Every
query builds its own result. The batch checks the cache before decoding.
After a miss it avoids measuring entries that cannot fit the full
64-entry cache. The separate pinned PDF handling still remembers
unavailable results and enforces the four-worker limit. All original
selection, integrity, source size and byte limits still apply.

## Results

Each pair is 049 then 054. Times are medians of six alternating
warm-process observations on Cloud Linux with other work running.
Each row covers four questions. Counts and one traced peak measurement
were taken on separate passes. Encoded bytes sum the lengths returned
by the compact encoder including intermediate checks, the final list
and any per-query budget checks. They measure repeated work, separate
from bytes delivered. Copies count top-level document deep copies.

| Files / distinct | Method | Wall ms | CPU ms | Copies | Encoded bytes | Peak traced bytes |
| --- | --- | --- | --- | --- | --- | --- |
| 8 / 8 | separate | 6.71 / 5.53 | 6.71 / 5.53 | 32 / 0 | 87,903 / 61,395 | 90,728 / 72,440 |
| 8 / 8 | batch | 4.34 / 3.17 | 4.35 / 3.14 | 32 / 0 | 95,658 / 69,150 | 95,778 / 78,558 |
| 64 / 64 | separate | 26.30 / 19.35 | 26.29 / 19.35 | 256 / 0 | 536,588 / 342,482 | 482,588 / 289,714 |
| 64 / 64 | batch | 21.19 / 15.17 | 21.19 / 15.13 | 256 / 0 | 550,700 / 356,594 | 544,264 / 352,039 |
| 512 / 512 | separate | 172.04 / 118.03 | 170.63 / 117.82 | 2,048 / 0 | 3,963,875 / 2,440,105 | 3,576,642 / 2,022,667 |
| 512 / 512 | batch | 192.77 / 138.43 | 192.71 / 136.75 | 2,048 / 0 | 3,971,516 / 2,447,746 | 3,634,776 / 2,081,150 |
| 512 / 8 | separate | 125.58 / 106.17 | 125.51 / 106.09 | 2,048 / 2,016 | 3,121,544 / 1,597,780 | 2,301,061 / 1,528,672 |
| 512 / 8 | batch | 115.04 / 90.77 | 102.21 / 76.33 | 2,048 / 2,016 | 3,129,185 / 1,605,421 | 2,306,138 / 1,533,469 |

All responses matched byte for byte. The largest unique batch still
cost more than separate calls in this sample. On duplicate inputs most
deep copies remain necessary. No inference about RSS, hardware, cold
startup, concurrent deployments or corpus-wide speed follows.

## Validation boundaries

The initial tests caught the repeated encoding and unnecessary cache
measurements. Independent review compared 46 groups of responses or
refusals including duplicates, mutable citations, corruptions, stale
receipts, comparison atomicity and a 2,097,152-byte report. The same
report failed at a one-byte-short limit. Increasing the report by one
byte exceeded the hard cap. A separate four-report and 36-context
comparison checked nested labels, Office members, raw offsets and PDF
unavailability after the regular cache filled.

## Validation and continuity

- [Parent #87](https://github.com/axendo79/ProjectNyx/pull/87) at `5550d33bcafc97a21b2748ff04a815ec2bd60bd7`.
  [Implementation](https://github.com/axendo79/ProjectNyx/commit/ecbd289ac99990142294f2ffae0b10c10001c218) on `codex/assignment-054`.
  [Draft review](https://github.com/axendo79/ProjectNyx/pulls?q=is%3Apr+head%3Acodex%2Fassignment-054).
- Cloud Linux with CPython 3.14.2, SQLite 3.50.4 and pytest 9.2.0.
  Focused checks recorded 316 passed in 31.35s. Full
  `python -B -m pytest -q -rs` recorded 3445 passed, 9 skipped in 590.90s (0:09:50).
  One legacy recovery, four representation, two lineage and two legacy
  checkpoint cases remained skipped. The cumulative validation checkout at [044 review](https://github.com/axendo79/ProjectNyx/commit/66309c44349bd9a31df7af3af04bc32c38f2bc14) plus
  the portability fix and ordered implementation patches had identical source and tests.
  Its 24 differences were documentation and measurement files.
  The fresh branch check recorded 460 passed in 46.38s
- `python -B scripts/check_docs.py --fix-none --quiet` reported zero
  failures with 80 baseline items and 102 design items unchecked before
  implementation commit. Normal repository hooks apply.
- Worktree `/workspace/ProjectNyx-054`, common Git directory
  `/workspace/ProjectNyx/.git`. The Cloud ledger, checksums, patch,
  full-history bundle and validation logs are in `/workspace/work/resume`
  under `054`. Authority and integration decisions remain separate.
