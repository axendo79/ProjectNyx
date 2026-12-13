# Assignment 028 — Where the full reconstruction CPU goes

[Probe](../../scripts/probe_audit_encoding.py) · [Probe checks](../../tests/test_audit_encoding.py)
· [Measurements](nodes.jsonl) · [Previous reference comparison](../assignment-023/README.md)

## Outcome

Keep the shared canonical serializer unchanged. In all nine synthetic
workloads, separately timing canonical JSON for the reconstructed nodes
cost more CPU than converting that JSON to UTF-8 and hashing it. Reusing
a configured standard-library encoder often reduced the serialization
timing, but the signatures and exception boundaries differed. The trial
is confined to a standalone probe. It cannot supply a digest to the
verifier and is absent from the service package.

## Repeat

Run `python -IB scripts/probe_audit_encoding.py --sizes 32 64 128 --repeat 4`
in a separate process. Use `python -B -m pytest -q tests/test_audit_encoding.py`
for control failures, input bounds and restoration of the original
digest function. Compare `report_sha256` and both node counts with
[019](../assignment-019/history.jsonl) and the reports with
[023](../assignment-023/current.jsonl) before comparing CPU costs.

The workload builds the same disposable projector 2 concentrated and
spread observations and projector 3 replacement chains. The independent
audit still computes each original digest. At every reconstructed leaf
and branch the observer separately repeats canonicalization, compares
the alternate encoding, hashes the original canonical text again and
requires equality with the original digest. Each arm alternates between
first and second position. The separate sequence hashes cover raw
32-byte digests in order within each kind. They cannot establish
interleaving across kinds.

Columns give call counts and median CPU milliseconds across four sums
of individual timings. JSON is the current serializer. Reuse is one bound
`JSONEncoder.encode` with matching flags. Hash includes UTF-8 conversion,
SHA-256 and hex formatting. All intervals include call and timing
overhead. These measurements exclude direct checks of retained-node
encodings, fixture setup, routing and unrelated audit work. They cannot
be added to obtain end-to-end latency.

| Events | Shape | Leaves | JSON | Reuse | Hash | Branches | JSON | Reuse | Hash |
| ---: | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 32 | concentrated | 2083 | 39.26 | 37.18 | 4.31 | 1922 | 12.06 | 9.54 | 2.48 |
| 32 | spread | 538 | 9.98 | 8.9 | 1.1 | 375 | 2.35 | 2.02 | 0.51 |
| 32 | transitions | 2083 | 52.52 | 46.58 | 6.04 | 1922 | 11.41 | 9.78 | 2.76 |
| 64 | concentrated | 8259 | 217.73 | 204.74 | 27.33 | 7938 | 71.01 | 51.15 | 16.74 |
| 64 | spread | 1090 | 25.62 | 30.1 | 3.37 | 767 | 7.0 | 6.85 | 2.92 |
| 64 | transitions | 8259 | 147.61 | 134.61 | 17.67 | 7938 | 47.01 | 37.71 | 10.52 |
| 128 | concentrated | 32899 | 639.81 | 596.62 | 79.78 | 32258 | 219.57 | 168.19 | 49.64 |
| 128 | spread | 2204 | 44.27 | 38.72 | 6.14 | 1561 | 11.58 | 7.79 | 1.95 |
| 128 | transitions | 32899 | 909.14 | 824.19 | 106.69 | 32258 | 273.41 | 211.23 | 58.52 |

For 128 concentrated events there were 32,899 leaf and 32,258 branch
calls. The leaf JSON median was 639.81 ms and leaf hashing was 79.78 ms.
The corresponding reuse value was 596.62 ms. At 64 spread events leaf
encoding cost more with reuse. Shared host noise and per-call clocks
limit the interpretation. The trial does not eliminate a single map
visit or establish any speedup in production.

## Independent challenges

All nine report hashes agreed with the earlier checks. An independent
observer checked 5, 8 and 32 events for each shape, including byte totals,
sequence hashes, report hashes and tips. The observer counted 1,118
original digest returns under the two smaller sizes and verified all
126 timing counters in the separate comparison. No alternate result
was passed back to the verifier.

At normal call depth the control matched 609 independent canonical
vectors and 42 typed or malformed cases. Four threads also completed
160 checks without observed carryover. However a direct alias fails
the existing `canonical_json(obj=...)` calling convention. A Python
wrapper can keep the keyword and still move the recursion failure point
by a frame. The reviewer observed a successful result where the baseline
raised `RecursionError`, and an unsupported value that changed error type.
With the standard library's pure Python fallback, nested inputs also
reached a different recursion boundary. Exact depths depend on the
calling stack. Comparing two routes through one library cannot establish
cross-runtime equivalence. No replacement, node-value memoization,
sampling or new acceptance policy follows from the timings.

## Validation and continuity

- `codex/assignment-028` in `/workspace/ProjectNyx-028` shares
  `/workspace/ProjectNyx/.git`. Parent [PR 61](https://github.com/axendo79/ProjectNyx/pull/61)
  at `da6dcb30bc192d4d92d07655e86f3fff79da8f49`. [Implementation](https://github.com/axendo79/ProjectNyx/commit/68782829a22b23ef19dfda0c13340b650f3f03c6) and
  [review status](https://github.com/axendo79/ProjectNyx/pulls?q=is%3Apr+head%3Acodex%2Fassignment-028).
  Cloud logs, patch, Git bundle and checksums are under `/workspace/nyx028`.
- Cloud Linux, Python 3.14.2, SQLite 3.50.4 and pytest 9.2.0.
  `python -B -m pytest -q -rs` passed 2,985 tests in 1123.03 seconds.
  The same nine skips as the 2,981-pass parent covered one legacy
  recovery case, four representation cases, two lineage cases and two
  legacy checkpoint cases. Source and tests matched the cumulative validation checkout. Twelve earlier documentation and measurement files differed.
- Four targeted probe checks passed.
  `python -B scripts/check_docs.py --fix-none --quiet` reported zero failures with 80 unchecked baseline and 102 unchecked design items.
  The normal repository hook checked each staged change. Earlier
  authority and integration checkpoints remain separate.
