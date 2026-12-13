# Assignment 032 — Release temporary discovery nodes on return

[Discovery](../../src/nyx/discovery.py) · [Reader](../../src/nyx/committed_storage.py)
· [Regressions](../../tests/test_discovery.py) · [Paired allocation results](revised.jsonl)

## Scope

The [first recall study](../assignment-030/README.md) found that many
unreachable lazy loaders could remain alive until cyclic collection.
A loader owns a per-snapshot cache. Branches can point back to the loader.
The loader and its reference constructor also refer to each other.

Only live discovery pages and details opt into early release. They return
plain records. A private cleanup callback clears that call's decoded
nodes and breaks the recursive reference before leaving the read
transaction, including on refusal. Direct snapshots and writers still
own their lazy references. No nodes are shared across calls. No new
cache, verification exception, collector setting or public API is added.
Never use this private scope when a lazy reference can escape.

## Checks

Run `python -B -m pytest -q tests/test_discovery.py -k scoped_discovery`.
All three projectors first failed the weak-reference checks. An early
object-based replacement also failed the new direct root copy test
because Python tried to copy a SQLite connection. The final change
retains the original function-based loaders. Tests temporarily suspend
automatic collection, check immediate release on successful and failed
reads, and keep a caller-owned snapshot and savepoint live throughout.

An independent review compared 132 outcomes, including 66 damaged
variants, on 2, 3 and 4. Results matched across caller transactions,
held subtrees, cached node identity, copying a lazy root, cursor methods,
both search modes, advancing publication, retries and stored SQL dumps.
An instrumented refusal retained its exception traceback. The cache
was empty and the recursive cell cleared before rollback. A separate
audit passed with the production loader forbidden.

## First search measurements

Repeat the [030 commands](../assignment-030/README.md#reproduction)
at this revision. The comparison uses [030 revised samples](../assignment-030/final.jsonl).
The intervening change added interruption tests only. Both sides use
the same probe. The full answer hashes, selected byte counts, event
counts, omitted rows, database sizes and first and repeated query SQL
counts all matched.

| Projector | Shape | Claims | Prior CPU ms | Revised CPU ms | Prior traced peak bytes | Revised traced peak bytes |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| 3 | wide | 8 | 42.03 | 20.03 | 481,858 | 205,541 |
| 3 | dense | 8 | 3.65 | 6.16 | 200,076 | 176,978 |
| 3 | wide | 32 | 93.51 | 103.48 | 1,257,062 | 768,520 |
| 3 | dense | 32 | 16.27 | 16.67 | 716,633 | 670,842 |
| 3 | wide | 104 | 422.34 | 725.27 | 7,749,134 | 2,463,011 |
| 3 | dense | 104 | 65.56 | 66.29 | 2,207,590 | 2,146,226 |
| 4 | wide | 8 | 23.81 | 22.47 | 481,377 | 204,825 |
| 4 | dense | 8 | 6.39 | 4.43 | 199,676 | 176,578 |
| 4 | wide | 32 | 105.07 | 90.86 | 1,386,101 | 767,885 |
| 4 | dense | 32 | 70.79 | 16.43 | 716,233 | 670,442 |
| 4 | wide | 104 | 380.68 | 378.38 | 4,912,445 | 2,470,481 |
| 4 | dense | 104 | 52.74 | 72.04 | 2,238,660 | 2,145,826 |

The new peak was lower in all twelve samples. Six first searches used
more CPU, including the wide 104-subject projector 3 case. Prompt
reclamation puts work inside the call that could have happened later.
Timings include other interpreter effects and substantial run-to-run
variation. These shared-host results support a narrower lifetime for
temporary allocations. They cannot predict service throughput, peak
process memory or device capacity.

## Isolating the lifetime effect

[Prior trial](prior-lifetime.jsonl) · [Revised trial](revised-lifetime.jsonl) ·
[Interleaved cost check](paired.jsonl)

On the same disposable 104-subject projector 3 database, six fresh views
per version gave the following ranges in traced Python bytes. A full
collection preceded each trial. Three ran with automatic collection and
three with it suspended inside the probe only. After each bounded answer
was hashed the view was discarded. The last column measures what remained
after an explicit full collection while the verified reader stayed open.

| Reader | Peak | Before collection | After collection |
| --- | ---: | ---: | ---: |
| Earlier | 7,816,150–7,835,271 | 5,414,096–5,433,305 | 3,458–22,667 |
| Revised | 2,496,669–2,515,602 | 52,226–71,491 | 3,366–22,631 |

One extra query with automatic collection suspended tracked a weak
reference to one nonempty root's loader per snapshot. Of 210 loaders,
210 remained on the earlier version and zero remained on the revision.
Full collection then left zero in both. The single-query test above
covers this observation without relying on a numeric memory threshold.

To repeat the diagnostic, use the wide input generator from
[the probe](../../scripts/probe_first_recall.py) and the exact query
`dict(fixture.QUERY, max_bytes=8192, max_items=8)`. After fixture
creation and a truncating WAL checkpoint, keep one `memory.checked`
context open. Warm one query and drop that view. For each repetition
collect, start `tracemalloc`, build a fresh `memory.View`, call `recall`,
hash the compact response and return only the hash. Record current
and peak traced bytes, collect, and record current bytes before stopping
tracing. Keep the collector state changes confined to a separate probe
process and restore its prior state on exit.

In a separate cost check, use one warmed query then one measured fresh
view per new process on that database, without tracing. Collect before
measuring. Time the following explicit full collection separately with
the result still live. The recorded order was 31, 32, 32, 31, 32, 31,
31, 32. All responses had the same digest. Median query CPU in four
trials per version went from 304.0 to 374.6 ms. Including the explicit
collection, the medians were 353.8 and 391.5 ms. The experiment does
not justify forcing collection in an application.

## Validation and continuity

- `codex/assignment-032` in `/workspace/ProjectNyx-032` shares
  `/workspace/ProjectNyx/.git`. Parent [PR 65](https://github.com/axendo79/ProjectNyx/pull/65)
  at `7d2ea963a548d19c52d1b4752e0ba80d9e17cbf7`. [Implementation](https://github.com/axendo79/ProjectNyx/commit/16297429e5391e6ce9a7f877ec41eceafbd33447) and
  [review status](https://github.com/axendo79/ProjectNyx/pulls?q=is%3Apr+head%3Acodex%2Fassignment-032).
  Cloud logs, patch, Git bundle and checksums are under `/workspace/nyx032`.
- Cloud Linux, Python 3.14.2, SQLite 3.50.4 and pytest 9.2.0.
  `python -B -m pytest -q -rs` passed 3,010 tests in 1260.85 seconds.
  The same nine skips as the 3,006-pass parent covered one legacy
  recovery case, four representation cases, two lineage cases and two
  legacy checkpoint cases. Source and tests matched the cumulative validation checkout. Fourteen earlier documentation and measurement files differed.
- 261 focused tests passed on the revised closure implementation, including the direct lazy-reference copy check.
  `python -B scripts/check_docs.py --fix-none --quiet` reported zero failures with 80 unchecked baseline and 102 unchecked design items.
  The normal repository hook checked each staged change. Earlier
  authority and integration checkpoints remain separate.
