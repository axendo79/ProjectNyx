# Assignment 012 — Repeated routing in complete historical audits

[Verifier](../../scripts/verify_store.py) · [Paired probe](../../scripts/probe_audit_routes.py)
· [Raw samples](results.jsonl) · [Regression tests](../../tests/test_full_map_audit.py)

## Exactly what is reused

[ADR 0025 `2](../../decisions/0025-incremental-result-commitment.md)
defines a key's route by hashing its canonical encoding. Values do not
participate in routing. Historical reconstruction can hash the same key
many times across different values, prefixes and roots. Only the routing
integer is reusable. For an exact string up to 512 code points, replay
can consult a 512-entry least-recently-used cache scoped to that replay.
Longer strings and non-string keys take the original path. Stored-tree
reconstruction uses its existing independent map of routes computed from
the keys in that traversal. Neither side obtains a route from the other.
No state persists between verification calls.

Each reconstruction still visits every member, hashes every exact leaf,
sorts the routed leaves, detects collisions and hashes every branch.
An altered value under an identical key must change the result. There is
no incremental insertion, trusting a stored root in place of reconstruction,
reuse of leaf hashes or change to proof generation. All header, lineage,
publication, pending and retained-content checks remain.

## Reproduce

```sh
python -IB scripts/probe_audit_routes.py --sizes 16 32 64 128 --repeat 6
```

Each row covers one generated database with the
[earlier deep history shapes](../../scripts/probe_deep_history.py).
Concentrated and spread use projector 2 and transitions use 3.
The control takes the same verifier path with route reuse disabled on
full rebuilds. The probe first checks result parity under instrumentation,
then alternates measurement order for six paired audits. CPU figures are
medians in milliseconds. Peak traced Python bytes come from a separate
pass and include report serialization. Database construction and native
SQLite memory are excluded. Each raw record also includes wall times and
the digest of the report excluding the temporary path.

| Shape | Events | Direct routes | Reused path routes | Leaf hashes each | Branch hashes each | Direct CPU | Reuse CPU | Change % | Direct peak B | Reuse peak B |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| concentrated | 16 | 567 | 68 | 531 | 450 | 32.49 | 32.63 | 0.4 | 658137 | 630647 |
| spread | 16 | 306 | 72 | 266 | 183 | 22.79 | 21.9 | -3.9 | 653287 | 662659 |
| transitions | 16 | 567 | 68 | 531 | 450 | 34.7 | 34.08 | -1.8 | 742238 | 730729 |
| concentrated | 32 | 2151 | 132 | 2083 | 1922 | 100.8 | 103.55 | 2.7 | 1486840 | 1380172 |
| spread | 32 | 618 | 144 | 538 | 375 | 48.85 | 52.17 | 6.8 | 1520441 | 1497089 |
| transitions | 32 | 2151 | 132 | 2083 | 1922 | 130.5 | 153.22 | 17.4 | 1745813 | 1697749 |
| concentrated | 64 | 8391 | 260 | 8259 | 7938 | 499.28 | 494.45 | -1.0 | 3425392 | 3204646 |
| spread | 64 | 1246 | 284 | 1090 | 767 | 156.87 | 174.32 | 11.1 | 3192794 | 3194410 |
| transitions | 64 | 8391 | 260 | 8259 | 7938 | 464.08 | 449.12 | -3.2 | 5458413 | 5189891 |
| concentrated | 128 | 33159 | 516 | 32899 | 32258 | 1441.01 | 1341.1 | -6.9 | 9877309 | 8707810 |
| spread | 128 | 2514 | 566 | 2204 | 1561 | 254.37 | 258.15 | 1.5 | 7803306 | 8079237 |
| transitions | 128 | 33159 | 516 | 32899 | 32258 | 1767.97 | 1643.52 | -7.0 | 11404240 | 14890804 |

At 128 events the concentrated and transition histories both required
516 route calculations instead of 33,159 and retained 32,899 leaf and
32,258 branch hashes. All 12 pairs reduced route work. CPU and allocation
results were mixed. The spread case at 128 used more median CPU and the
transition case at 128 used more peak Python memory. At 32 events all
three CPU medians increased on this shared host. This change removes
repeated pure hash calculations. It does not establish a general latency
or memory improvement. Full reconstruction of a growing belief still
visits its accumulated history at every step. Histories exceeding the
cache size may evict entries before reuse.

## Independent checks

Two repeated-routing tests initially counted 567 route computations for
36 distinct keys at 16 events. Both passed with the change. The existing
insertion-reference test accepts the internal optional routing argument
while still rebuilding independently and comparing complete results.
Other tests exercise invalid keys, Unicode, 512-entry eviction, oversized
keys, forced collisions, changed values and fresh verifier instances.

An independent comparison with the prior verifier matched all 138 full
reports and ordered digest outputs, including 40 failing reports. It
covered pending and published prefixes on older projectors, both indexed
profiles, damaged old leaves and headers, equal-count substitutions, a
rehashed wrong candidate, invalid orphan nodes, reversed branches, strict
duplicate keys and forced collisions. Rechecking pristine stores after
damage also matched. The verifier remained independent of production
reducers, typed reads, index queries and incremental tree construction.

## Validation and continuity

- `codex/assignment-012` in `/workspace/ProjectNyx-012` shares
  `/workspace/ProjectNyx/.git`. Parent [PR 45](https://github.com/axendo79/ProjectNyx/pull/45)
  at `740be005a8e75a942475ae68dd9ebb81deafc8d9`. [Implementation](https://github.com/axendo79/ProjectNyx/commit/52a9cbfd42fcada595970252dbd6a8173697ffb2) and
  [review status](https://github.com/axendo79/ProjectNyx/pulls?q=is%3Apr+head%3Acodex%2Fassignment-012).
  Cloud logs, patch, Git bundle and checksums are under `/workspace/nyx012`.
- Cloud Linux, Python 3.14.2, SQLite 3.50.4 and pytest 9.2.0.
  `python -B -m pytest -q -rs` passed 2,810 tests in 735.90 seconds.
  The same nine skips as the 2,806-pass parent covered one legacy
  recovery case, four representation cases, two lineage cases and two
  legacy checkpoint cases. Source and tests matched the cumulative validation checkout. The nine differences were earlier documentation and measurement files.
- The focused audit and selector run passed 342 tests with eight pre-existing representation, lineage and checkpoint skips.
  `python -B scripts/check_docs.py --fix-none --quiet` reported zero failures with 80 unchecked baseline and 102 unchecked design items.
  The normal repository hook checked each staged change. Earlier
  authority and integration checkpoints remain separate.
