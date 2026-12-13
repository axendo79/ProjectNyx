# Assignment 030 — First recall after a verified opening

[Probe](../../scripts/probe_first_recall.py) · [Original](before.jsonl) · [Revised](final.jsonl)
· [Detail tests](../../tests/test_candidate_read_work.py) · [Probe tests](../../tests/test_first_recall.py)

## What changed

On projectors 3 and 4, discovery detail loaded a belief and then the
public set reader loaded that entire belief again. Both calls used the
same transaction. The reader now feeds the first snapshot and decoded
belief through the same private per-member checks used by direct sets.
Each candidate must still match the independently indexed exact canonical
value. Each ending relation or absence of a relation is still checked.
There is no reuse between calls. Public selectors, handles, cutoff checks,
caller savepoints, the projector 2 detail path and verification are intact.

Discovery returns both the belief and live rows. A live row comes from
the independent index decode, keeping even nested values separately
editable. Direct set reads still return the collection's live rows. In
an initial variation that kept both copies on the direct path, reading
40 live candidates increased peak traced bytes from about 670,000 to
821,000. Preserving the original set-only choice brought this back to
about 670,000 on both projectors.

## Reproduction

Use a fresh process for each projector in each checkout. For the parent
copy only `scripts/probe_first_recall.py` from this review. The probe
uses its own temporary homes, the existing test writer clock and invented
inputs. No external database or model is used.

```sh
python -IBS scripts/probe_first_recall.py --projector-version 3 --sizes 8 32 104 --repeat 3
python -IBS scripts/probe_first_recall.py --projector-version 4 --sizes 8 32 104 --repeat 3
```

Each pair has the same number of mention and observation events. Wide
inputs have many different subjects called Harbor, each with one
candidate. Dense inputs put all observations on a single Harbor subject
and give the other subjects unrelated names. The 104-subject case spans
the default discovery page boundary. A query can display up to eight
whole rows in 8,192 bytes. Input events and write receipts give the
expected full row bytes, independently of the database read. Each probe
also requires a separate complete result. All twelve pairs agreed on
its SHA-256, exact bounded rows, counts, database size and distinct
node queries. All relation lookup counts equalled the total claims.
Repeating the same query in the same view issued no more SQL.

## Results

Times are median process CPU milliseconds. Peaks are individual Python
allocation trials in bytes. The first search constructs a new view on
the existing verified transaction, with no stored results in that view.
Only the first search columns show both versions. Remaining times are
from the revised version. SQL counts and allocations were collected
separately from timing. The raw files include elapsed time and DB bytes.

| Projector | Shape | Claims | Old node reads | New node reads | Old first | New first | Old peak | New peak | Audit | Warm | Dictionary | SQLite |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 3 | wide | 8 | 290 | 210 | 24.98 | 42.03 | 642,029 | 481,858 | 24.38 | 0.15 | 0.09 | 0.53 |
| 3 | dense | 8 | 81 | 47 | 7.20 | 3.65 | 308,046 | 200,076 | 97.51 | 0.07 | 0.08 | 0.21 |
| 3 | wide | 32 | 1436 | 1073 | 171.21 | 93.51 | 1,240,597 | 1,257,062 | 108.58 | 0.10 | 0.08 | 1.14 |
| 3 | dense | 32 | 282 | 152 | 24.27 | 16.27 | 1,081,504 | 716,633 | 379.73 | 0.12 | 0.08 | 1.47 |
| 3 | wide | 104 | 5544 | 4197 | 882.79 | 422.34 | 3,606,805 | 7,749,134 | 697.84 | 1.51 | 0.12 | 11.18 |
| 3 | dense | 104 | 864 | 446 | 118.65 | 65.56 | 3,428,232 | 2,207,590 | 1470.65 | 0.20 | 0.10 | 14.09 |
| 4 | wide | 8 | 290 | 210 | 27.52 | 23.81 | 648,464 | 481,377 | 28.26 | 0.42 | 0.07 | 0.32 |
| 4 | dense | 8 | 81 | 47 | 8.34 | 6.39 | 308,544 | 199,676 | 21.50 | 0.13 | 0.24 | 0.30 |
| 4 | wide | 32 | 1436 | 1073 | 137.36 | 105.07 | 1,418,114 | 1,386,101 | 110.80 | 0.35 | 0.18 | 1.05 |
| 4 | dense | 32 | 282 | 152 | 41.90 | 70.79 | 1,081,968 | 716,233 | 251.66 | 0.11 | 0.11 | 2.12 |
| 4 | wide | 104 | 5544 | 4197 | 800.07 | 380.68 | 8,851,531 | 4,912,445 | 932.88 | 0.85 | 0.29 | 7.12 |
| 4 | dense | 104 | 864 | 446 | 90.62 | 52.74 | 3,393,266 | 2,238,660 | 1337.47 | 0.35 | 0.06 | 3.44 |

An audited open includes the full verifier, attribution and close.
The first and warm times include checking the expected display. Neither
includes the service transport. The dictionary and indexed in-memory
SQLite controls receive live rows in advance, sort, pack and check them.
They perform no history verification. Both beat the first search here.

Node reads fell in every pair. First-search CPU increased for projector
3 wide at eight and projector 4 dense at 32. The traced peak increased
for projector 3 wide at 32 and 104. The 104-row change was substantial.
These short shared-host samples include interpreter and collection
effects. No device or overall latency improvement is established.

## Allocation follow-up

On a separate 104-subject projector 3 fixture, collecting before each
isolated query gave roughly 10.1 MB peak for the parent and 7.8 MB for
the revision. After the view returned, roughly 7.7 and 5.4 MB respectively
remained traced until explicit cyclic collection. In a separate run
with automatic collection suspended, weak references to the snapshot
loaders showed 314 of 314 and 210 of 210 still alive after returning,
and zero after collection. The connection was open throughout. The
loader's cache holds nodes which in turn refer to the loader. This
makes the peak sensitive to the collection schedule. The observations
motivate testing earlier disposal of temporary reader caches. No
collector configuration or cache lifetime changes ship here.

## Independent challenge

Both strengthened work-count tests initially found two root inventories.
Each now requires one, checks that a detail never reads the same node
twice, and verifies mutation isolation across partitions. A separate
comparison on 2, 3 and 4 produced 93 byte-identical outcomes including
51 damaged variants. It covered nested JSON values, publication advancing
under a pinned reader, all three Python autocommit modes, refusals and
savepoints. The same comparison passed on the final set-only revision.
Four-member details on 3 and 4 went from 36 node reads to 18 with four
relation checks in both versions. Projector 2 retained 18 node reads,
one inventory and zero relation reads. Its existing live list still
aliases its returned belief.

## Validation and continuity

- `codex/assignment-030` in `/workspace/ProjectNyx-030` shares
  `/workspace/ProjectNyx/.git`. Parent [PR 63](https://github.com/axendo79/ProjectNyx/pull/63)
  at `6a9e353b04042a25fa378dc38e3fbb397a5ffa3e`. [Implementation](https://github.com/axendo79/ProjectNyx/commit/387ee972e7c4f4e344b8236e78219130cb25f516) and
  [review status](https://github.com/axendo79/ProjectNyx/pulls?q=is%3Apr+head%3Acodex%2Fassignment-030).
  Cloud logs, patch, Git bundle and checksums are under `/workspace/nyx030`.
- Cloud Linux, Python 3.14.2, SQLite 3.50.4 and pytest 9.2.0.
  `python -B -m pytest -q -rs` passed 2,996 tests in 1228.06 seconds.
  The same nine skips as the 2,990-pass parent covered one legacy
  recovery case, four representation cases, two lineage cases and two
  legacy checkpoint cases. Source and tests matched the corrected cumulative validation checkout. Thirteen earlier documentation and measurement files differed.
- 231 focused tests passed. The first cumulative run inherited the [029 parser issue](../assignment-029/README.md). The selector guard passed after the correction and the full suite ran again.
  `python -B scripts/check_docs.py --fix-none --quiet` reported zero failures with 80 unchecked baseline and 102 unchecked design items.
  The normal repository hook checked each staged change. Earlier
  authority and integration checkpoints remain separate.
