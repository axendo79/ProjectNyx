# Assignment 017 — Verified reads at local profile limits

[Workload](../../scripts/probe_service_capacity.py) · [Checks](../../tests/test_service_capacity.py)
· [Raw measurements](samples.jsonl)

## Exercise

```bash
for version in 3 4
do
  python -IB scripts/probe_service_capacity.py --projector-version "$version" --profile compact --events 64 256 512
  python -IB scripts/probe_service_capacity.py --projector-version "$version" --profile standard
done
```

Use a disposable Cloud development checkout with SQLite FTS5. There is no
operational path argument. Each size gets a fresh worker and one invented
agent. The synthetic history comes from the [003 workload](../assignment-003/evaluation.md).
The underlying client publishes each generated event. Build time excludes
the supervisor's per-request admission overhead. It cannot predict the
cost of loading a full service by repeated remote calls.

Reopen under one supervisor. Compare four calls with one mixed batch on
the same store, in that order. The read key performs a live lookup, an
intentionally short preferred lookup, a historical inventory including
ended rows, and a miss. The batch performs one complete independent audit
instead of four. Check each decoded answer against the corresponding
input-side evidence and compare every returned field between the two
paths. Read the original four-event prefix before correction and expiry
using separate replay. Compare receipt hashes, cutoff, identity, counts
and exact context size. Repeat the batch with Python allocation tracing.

At the 512 and 2,048 event ceilings an ordered batch with an existing ID
and one new ID must be refused before returning any receipts. An exact
retry of the first event must still return the original committed
envelope, payload fields and unchanged publication. The new receipt uses
JSON false for the redaction flag. A retry reads SQLite integer zero.
The probe checks those two representations explicitly. No normalization
or change to the service or database. The checkpointed database digest
must be unchanged and no WAL may remain after the worker closes.

## Observed resource use

Four calls, batch, replay of the four-event prefix and retry are process
CPU milliseconds. Wall is batch elapsed milliseconds. Peak Python bytes
are traced separately during another batch. They exclude native SQLite
allocations. Worker peak is Linux maximum resident set in KiB across the
whole process, including fixtures, controls and tracing. DB bytes measure
the checkpointed file. These are single observations per shape and mode
on a shared Cloud host with concurrent tests. They are not a latency
guarantee or a device qualification.

| Projector | Events | Four calls | Batch | Replay | Retry | Wall | Peak Python bytes | Worker peak KiB | DB bytes |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 3 | 64 | 416.5 | 95.8 | 105.7 | 4.8 | 95.8 | 3264529 | 40364 | 1105920 |
| 3 | 256 | 2525.0 | 608.2 | 494.4 | 17.2 | 608.2 | 19974011 | 74244 | 4648960 |
| 3 | 512 | 6906.5 | 1674.7 | 1289.1 | 20.2 | 2062.5 | 51942359 | 131648 | 10072064 |
| 3 | 2048 | 39039.5 | 17366.4 | 10786.1 | 95.8 | 22276.6 | 447237198 | 689552 | 47079424 |
| 4 | 64 | 633.6 | 124.0 | 133.0 | 29.9 | 150.4 | 3271519 | 40236 | 1105920 |
| 4 | 256 | 2673.6 | 630.6 | 645.3 | 11.5 | 759.1 | 19991156 | 74160 | 4673536 |
| 4 | 512 | 6571.5 | 2102.4 | 1780.4 | 22.5 | 2456.9 | 51423327 | 130888 | 10088448 |
| 4 | 2048 | 42971.9 | 10403.3 | 10105.1 | 58.4 | 13577.4 | 448470310 | 689636 | 47108096 |

All four current answers used 1,223, 818, 2,228 and 0 context bytes
respectively. The second omitted one live row. The aggregate answer was
incomplete even though the other three items were complete. The earlier
answer used 1,231 bytes. A short result still required verification of
the store. Growth depends on the shape of history. These fixtures spread
most events across different subjects. See also the [concentrated test](../assignment-012/README.md).

## Simpler controls

The controls perform **one warm live lookup** over precomputed rows,
without auditing history, reading an enrolled store or authenticating
the request. CPU is median microseconds per lookup over three runs of
250 calls. SQL bytes cover the combined table, literal index and FTS5
inventory. No durable recovery, mixed batch or historical parity is
claimed for these controls.

| Projector | Events | Dictionary | SQLite | FTS5 | Chronological | SQL bytes |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| 3 | 512 | 32.0 | 68.7 | 103.5 | 110.3 | 184320 |
| 3 | 2048 | 38.8 | 84.7 | 122.3 | 324.7 | 659456 |
| 4 | 512 | 38.2 | 73.7 | 227.4 | 221.3 | 184320 |
| 4 | 2048 | 20.1 | 65.8 | 86.4 | 426.5 | 659456 |

The dictionary and exact SQLite lookup returned the three labelled live
records at far lower cost. Token-based FTS5 also returned the near name.
The chronological control spent its available space on later unrelated
rows. The controls are useful when a caller needs a lookup and can
maintain its own trusted transition state. Their costs cannot be used
as an estimate of full verification time.

## Review

Independent review demonstrated that agreement alone could conceal a
shared error. The original harness accepted injected binding and prefix
changes, false byte and row counts, and an erroneous retry with an empty
payload. The corrected harness refused all three and retained the healthy
baseline. Tests also inject a historical cutoff change. All six compact
runs repeated the earlier batch SHA-256 after adding the checks. A
lowered in-memory event ceiling is used only in the quick test. The
measurements above use the actual profile limits.

## Validation and continuity

- `codex/assignment-017` in `/workspace/ProjectNyx-017` shares
  `/workspace/ProjectNyx/.git`. Parent [PR 50](https://github.com/axendo79/ProjectNyx/pull/50)
  at `202c55e16145bcbebfbb2355d74e819ca235e129`. [Implementation](https://github.com/axendo79/ProjectNyx/commit/d666874c7fcfafd4efeebf35e50137a9f009ab4a) and
  [review status](https://github.com/axendo79/ProjectNyx/pulls?q=is%3Apr+head%3Acodex%2Fassignment-017).
  Cloud logs, patch, Git bundle and checksums are under `/workspace/nyx017`.
- Cloud Linux, Python 3.14.2, SQLite 3.50.4 and pytest 9.2.0.
  `python -B -m pytest -q -rs` passed 2,891 tests in 1112.76 seconds.
  The same nine skips as the 2,881-pass parent covered one legacy
  recovery case, four representation cases, two lineage cases and two
  legacy checkpoint cases. All code and tests matched the cumulative gate. Seven earlier documentation files differed.
- Ten focused tests passed, including altered replies and explicit ceiling checks.
  `python -B scripts/check_docs.py --fix-none --quiet` reported zero failures with 80 unchecked baseline and 102 unchecked design items.
  The normal repository hook checked each staged change. Earlier
  authority and integration checkpoints remain separate.
