# Assignment 019 — Retained branch memory in the independent audit

[Verifier](../../scripts/verify_store.py) · [Graph tests](../../tests/test_audit_retention.py)
· [Earlier measurements](../assignment-017/samples.jsonl) · [Current measurements](samples.jsonl)

## Why the peak grew

The verifier visits all retained commitment nodes, including unreachable
nodes, before it rebuilds the roots it needs. Previously each valid branch
kept a fresh dictionary containing every key and value below it. Successive
versions retained many copies of the same entries. Even without requesting
any root, 96 distinct inserted keys produced 9,637 dictionary entries
in that part of the audit. During historical verification a second cache
held the expanded dictionaries for every declared root.

The structural walk now keeps one reference pair per validated branch.
It still parses, canonicalizes and checks the hash of every stored node.
A valid leaf supplies its complete value and its minimum and maximum
route, both identical. Each nonempty branch checks both children. The
maximum route on the left must be strictly smaller than the minimum on
the right. Since an identical key has one route, it cannot appear on
both sides. A routing collision cannot straddle that split either.
Disjointness alone would be insufficient. Both extrema of each child
must also match the declared canonical prefix and side. A routing interval
is contiguous, so its interior cannot escape those constraints.

For each declared root the verifier enumerates the validated graph in
left-before-right order, constructs the entire logical map and independently
rebuilds the root from its contents. It retains a success or failure flag
for reconstruction of that digest in this audit. A second request expands
the map again. A recorded hash mismatch still fails the report. No logical
event, proof step, history prefix or retained node is sampled or skipped.
The verifier's independent Layer A replay and previous-root calculations
are unchanged. No operational tree updater, incremental replay cache,
stored header shortcut, schema, service policy or authority change.

## Checks

Run `python -B -m pytest -q tests/test_audit_retention.py tests/test_verify_store.py tests/test_full_map_audit.py`.
The 96-key test initially failed on the size of the member cache.
After correction that cache held just 96 single-entry leaf dictionaries
and shared branch references. The test checks the typed contents of every
prefix in both directions and requires exactly one full rebuild per
distinct root. Extra unreferenced damaged branches remain visible in
the audit even if no top-level root is requested.

A separate reviewer compared the prior verifier against this version
over 138 full reports. All reports and ordered digest sequences agreed,
including 40 failing reports. A further 39 graph fixtures in three
insertion orders produced 117 matching comparisons of reports, ordered
typed maps, repeated retrieval, route extrema and hashes. These included
overlap, invalid child sides despite disjoint routes, malformed and
unreachable nodes, collisions, shared subtrees across versions, cycles,
JSON null, false, signed zero, and a valid chain of 256 branch decisions.
The reviewer also checked that production reconstruction was never used.

## Resource comparison

Repeat the [capacity exercise](../assignment-017/README.md#exercise) on
the 017 and 019 review branches. Use the same Python and SQLite versions.
Match each row by projector, profile and event count. Check the returned
batch SHA-256, byte budgets, capacities and checkpointed file sizes before
comparing resource use. The intervening 018 opt-in interface is not called
by this workload.

Old and new Python peaks are traced bytes for a separate repeated batch.
Worker peaks are Linux KiB over the entire process including setup, tracing
and controls. Batch CPU is milliseconds without tracing. Single samples on
a shared host are sensitive to competing processes. These tables do not
establish a general time improvement or device support.

| Projector | Events | Old Python | New Python | Change % | Old worker | New worker | Old CPU | New CPU |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 3 | 64 | 3264529 | 2955149 | -9.5 | 40364 | 40096 | 95.8 | 144.6 |
| 3 | 256 | 19974011 | 15298785 | -23.4 | 74244 | 69036 | 608.2 | 466.1 |
| 3 | 512 | 51942359 | 32508239 | -37.4 | 131648 | 110780 | 1674.7 | 1587.5 |
| 3 | 2048 | 447237198 | 154016178 | -65.6 | 689552 | 390700 | 17366.4 | 8028.7 |
| 4 | 64 | 3271519 | 2962282 | -9.5 | 40236 | 40200 | 124.0 | 119.9 |
| 4 | 256 | 19991156 | 15319870 | -23.4 | 74160 | 69208 | 630.6 | 479.3 |
| 4 | 512 | 51423327 | 32769148 | -36.3 | 130888 | 111448 | 2102.4 | 2186.3 |
| 4 | 2048 | 448470310 | 151714889 | -66.2 | 689636 | 385664 | 10403.3 | 8937.7 |

The eight paired batch hashes, context sizes and file sizes matched.
Traced batch peaks were smaller in all eight comparisons. At 2,048
events the traced peak dropped by 65.6% and 66.2% for projectors 3 and 4
respectively. Worker peaks fell from 689,552 to 390,700 KiB and from
689,636 to 385,664 KiB. Those measures cover different intervals and
cannot be added. CPU increased in two samples, projector 3 at 64 events
and projector 4 at 512 events. The experiment does not isolate CPU noise
or establish how concentrated histories will behave.

Complete historical reconstruction of growing individual beliefs can still
require quadratic total member visits. Parsed nodes and replayed data stay
resident for an audit. No process memory or response deadline is guaranteed.

## Concentrated histories

Compare [earlier samples](../assignment-012/results.jsonl) with the
[new run](history.jsonl) of
`python -IB scripts/probe_audit_routes.py --sizes 32 64 128 --repeat 4`.
Concentrated and spread use projector 2. Transitions use projector 3.
The table compares the route reuse arm on each revision. The samples came
from different runs on a shared host. Peaks are traced Python bytes in a
separate audit. CPU columns are median milliseconds over the indicated
runs. Counts are leaf and branch digest calls for one audit.

| Events | Shape | Old runs | New runs | Leaf | Branch | Old peak | Old CPU | New peak | New CPU |
| ---: | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 32 | concentrated | 6 | 4 | 2083 | 1922 | 1380172 | 103.55 | 1480362 | 140.11 |
| 32 | spread | 6 | 4 | 538 | 375 | 1497089 | 52.17 | 1372491 | 78.74 |
| 32 | transitions | 6 | 4 | 2083 | 1922 | 1697749 | 153.22 | 1806399 | 181.14 |
| 64 | concentrated | 6 | 4 | 8259 | 7938 | 3204646 | 494.45 | 3861676 | 387.61 |
| 64 | spread | 6 | 4 | 1090 | 767 | 3194410 | 174.32 | 3103334 | 152.11 |
| 64 | transitions | 6 | 4 | 8259 | 7938 | 5189891 | 449.12 | 4759657 | 477.2 |
| 128 | concentrated | 6 | 4 | 32899 | 32258 | 8707810 | 1341.1 | 7827037 | 1675.47 |
| 128 | spread | 6 | 4 | 2204 | 1561 | 8079237 | 258.15 | 6539020 | 317.64 |
| 128 | transitions | 6 | 4 | 32899 | 32258 | 14890804 | 1643.52 | 9106224 | 1580.21 |

All nine canonical report hashes and both arms' route, leaf and branch
counts agreed with the earlier exercise. Peaks rose for 32 and 64
concentrated events and 32 transitions. All three 128-event peaks fell.
CPU moved in both directions. At 128 events one growing belief incurred
32,899 leaf calls against 2,204 spread over small beliefs. Sharing the
stored structure does not remove that reconstruction cost.

## Validation and continuity

- `codex/assignment-019` in `/workspace/ProjectNyx-019` shares
  `/workspace/ProjectNyx/.git`. Parent [PR 52](https://github.com/axendo79/ProjectNyx/pull/52)
  at `aeaed56d0311ac61fd9e104df33e24ec0f614995`. [Implementation](https://github.com/axendo79/ProjectNyx/commit/99cc02a4c6ca7ad143efa35a066f31ade873abc2) and
  [review status](https://github.com/axendo79/ProjectNyx/pulls?q=is%3Apr+head%3Acodex%2Fassignment-019).
  Cloud logs, patch, Git bundle and checksums are under `/workspace/nyx019`.
- Cloud Linux, Python 3.14.2, SQLite 3.50.4 and pytest 9.2.0.
  `python -B -m pytest -q -rs` passed 2,905 tests in 878.06 seconds.
  The same nine skips as the 2,898-pass parent covered one legacy
  recovery case, four representation cases, two lineage cases and two
  legacy checkpoint cases. Source and tests matched the cumulative validation checkout. Eleven previous documentation and measurement files differed.
- 115 targeted checks passed with the eight existing verifier skips.
  `python -B scripts/check_docs.py --fix-none --quiet` reported zero failures with 80 unchecked baseline and 102 unchecked design items.
  The normal repository hook checked each staged change. Earlier
  authority and integration checkpoints remain separate.
