# Assignment 049 — Reuse one selected source snapshot across a batch

[Python API](../../scripts/intake_context.py) · [Review](../../scripts/intake_review.py)
· [Tests](../../tests/test_intake_batch.py) · [Observations](observations.jsonl)
· [Reproduction](REPRODUCE.md)

## Scope

The caller supplies one staging root, one collection/revision map and
optionally trusted receipts for every selected collection. One to 16
queries may vary their literal or comparison selector, row count and
per-answer byte limit. Individual requests cannot override the snapshot,
pins or PDF decoder. A batch returns a list in request order. The compact
ASCII list including commas and brackets must fit the aggregate limit,
at most 1 MiB. Any invalid request or excess refuses the whole call.
Successful responses keep their own coverage, failure and omission
metadata. A caller must check every one.

The first selection verifies all requested bytes in one transaction
and closes the catalog before decoding. All queries use this same
evidence even if a newer capture commits during the call. Latest means
latest in that selection. A new request performs a new check. There is
no cross-call cache or reusable verification token. Each returned
scope and citation is independently mutable by the caller.

Identical original bytes with the same lowercase extension can share a
decoder result. Ordinary cache admissions stop at 64 entries, 4,096
units, 4,096 HTML mapping entries or 4 MiB of charged inputs. Charge
raw and rendered bytes, character offset arrays, locator and role and
session strings. This accounting omits interpreter overhead and cannot
bound process memory. Entries outside the limits are decoded again as
needed. With a supplied wheel, up to four distinct PDF projections
are retained separately, including unavailable responses. A failed
PDF worker is never retried inside that batch. Each answer still runs
its individual matching, declaration checks and complete report budget.

## Checks

Run `python -B -m pytest -q tests/test_intake_batch.py`. Independent
review compared 64 contexts in four batches and 12 full reviews with
the preceding reader. It checked publication inside selection,
historical reconstruction, exact aggregate and per-answer boundaries,
corruption and invalid late requests. A separate Office and PDF review
compared 46 contexts and the fifth-worker refusal across seven catalogs.
A simulated timeout stayed unavailable throughout a 15-query batch.

A stress case with 32 documents containing 1,024 HTML entities each
showed that counting just raw and rendered text missed substantial map
overhead. The initial 196,960 charged bytes corresponded to a traced
peak of 7,558,299 bytes. Charging offsets, labels and mapping entries
reduced that peak to 1,456,556. Separate reads used 554,492 bytes on
the rerun. Pressure comparisons included 4,194,304 versus 4,194,305
charged bytes, 4,096 versus 4,097 mapping entries, 67 small documents,
and nine 256 KiB text files. Every response still matched.

## Cloud Linux observations

Group the [048 cases](../assignment-048/README.md) by identical
scope and compare grouped lists with separate calls. The other
cases use the [044 files](../assignment-044/README.md) and four queries
per selection. Each cell below shows separate calls then one batch.
Time and allocation columns are medians of three observations. The
allocation and count passes run separately from timing. Results had
identical compact response bytes including omitted counts.

| Case | Verified blobs | Field decodes | Elapsed ms | CPU ms | Traced peak bytes |
| --- | --- | --- | --- | --- | --- |
| 21 queries | 94 / 26 | 94 / 26 | 21.74 / 15.25 | 21.56 / 15.26 | 85,528 / 89,801 |
| 8 files | 32 / 8 | 32 / 8 | 6.93 / 4.32 | 6.93 / 4.33 | 71,487 / 75,530 |
| 64 files | 256 / 64 | 256 / 64 | 27.11 / 17.25 | 27.11 / 17.25 | 456,172 / 508,451 |
| 256 files | 1,024 / 256 | 1,024 / 832 | 111.86 / 99.21 | 111.64 / 98.99 | 1,738,077 / 1,790,282 |
| 512 files | 2,048 / 512 | 2,048 / 1,856 | 227.80 / 270.29 | 221.19 / 234.28 | 3,567,175 / 3,530,076 |

At 512 files the batch took longer even with fewer blob checks. At
smaller sizes retained material often raised peak traced allocations.
Use this option when a shared snapshot is required. No general speed
or memory advantage is established.

## Validation and continuity

- [Parent #82](https://github.com/axendo79/ProjectNyx/pull/82) at `b7acb2013f4f979b6ce3a73d87a8d56fc948a2b6`.
  [Implementation](https://github.com/axendo79/ProjectNyx/commit/4f63e508d02e0f68052c961dab8c7543a47efcbe) on `codex/assignment-049`.
  [Draft review](https://github.com/axendo79/ProjectNyx/pulls?q=is%3Apr+head%3Acodex%2Fassignment-049).
- Cloud Linux with CPython 3.14.2, SQLite 3.50.4 and pytest 9.2.0.
  Focused checks recorded 213 passed in 13.53s. Full
  `python -B -m pytest -q -rs` recorded 3284 passed, 9 skipped in 560.00s (0:09:19).
  One legacy recovery, four representation, two lineage and two legacy
  checkpoint cases remained skipped. The cumulative validation checkout at [044 review](https://github.com/axendo79/ProjectNyx/commit/66309c44349bd9a31df7af3af04bc32c38f2bc14) plus
  the portability fix and ordered implementation patches had identical source. The new explicit LF fixture yields the same Linux bytes and was checked separately with CRLF before branch validation.
  Its 13 differences were documentation and measurement files.
  The fresh branch check recorded 300 passed in 18.48s
- `python -B scripts/check_docs.py --fix-none --quiet` reported zero
  failures with 80 baseline items and 102 design items unchecked before
  implementation commit. Normal repository hooks apply.
- Worktree `/workspace/ProjectNyx-049`, common Git directory
  `/workspace/ProjectNyx/.git`. The Cloud ledger, checksums, patch,
  full-history bundle and validation logs are in `/workspace/work/resume`
  under `049`. Authority and integration decisions remain separate.
