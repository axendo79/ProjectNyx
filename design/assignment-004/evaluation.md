# Local service operating costs

[Reproducible probe](../../scripts/probe_local_memory.py) ·
[Machine-readable samples](samples.jsonl) · [Service guide](../../examples/local/README.md)

The dictionary and literal SQLite controls returned the same three live
readings as the verified service at much lower lookup cost. Sharing a
verified snapshot reduced repeated work in these mixed batches. Even
a response of only 1,223 evidence bytes needed more work as history grew.
Do not size an operational host from these fixtures.

## Reproduction

Use the minimal environment in the guide, with SQLite FTS5. No outside
store, authentication service or inference server is consulted.

```bash
for p in 3 4
do
  python -IB scripts/probe_local_memory.py --projector-version "$p" --distractors 0 8 32 64 128 --repeat 3
done
```

The probe adapts the [Assignment 003 fixture](../assignment-003/evaluation.md)
and its explicit transitions. It creates one fresh compact deployment per
worker and seeds one store using the existing client and a deterministic
writer clock. Two subjects share the exact name “Harbor”. An annex has a
similar name. Three current readings include a disagreement. Two earlier
readings have explicit correction or expiry events. Each unrelated device
adds two events. Testing begins after ingestion and a SQLite checkpoint.

The measurements are three warmed medians on shared Linux Cloud compute
with Python 3.14.2 and SQLite 3.50.4. Validation jobs overlapped. For short
control calls, each timing sample averages 250 calls. The direct service
measurement includes request decoding, authorization, verified retrieval,
packing, response encoding and decoding. CPU uses process time. Wall time
uses a monotonic performance clock. A separate call records Python peak
allocation with tracing enabled. Worker RSS is the Linux high-water mark
through setup, comparisons and direct trials before launching HTTP. It
includes interpreter and SQLite overhead. The HTTP column times the same
batch on a separately started server with a new connection per call.
It excludes startup and reports only wall time. These are separate samples
under changing load. Do not subtract them to estimate network overhead.

## Mixed task

1. Exact current recall with a 2,048-byte budget.
2. The same lookup with a known preferred ID and 840 bytes. It must keep
   the old target first and disclose truncation.
3. All five matching historical rows including both endings, with 4,096 bytes.
4. An absent literal, with 512 bytes and a complete empty answer.

The responses used 1,223, 818, 2,228 and zero decoded context bytes.
The probe compares every packed row against the generated input rows,
including the shared receipt hashes. It checks the whole response from
separate calls against the individual batch results plus common metadata,
then compares the HTTP reply with the direct batch. It rejects drift in
the checkpointed database or a surviving WAL. No response cache survives
a request. Three requests share the same search key, favoring batch reuse.

Times are milliseconds. DB is the Nyx main file in bytes. Batch allocation
is the peak traced Python allocation in bytes for the direct mixed batch.
RSS is in KiB. Separate and batch columns refer to direct calls.

| Projector | Events | DB | RSS | Batch allocation | Separate wall | Batch wall | Separate CPU | Batch CPU | HTTP batch wall |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 3 | 10 | 348,160 | 34,848 | 408,703 | 119.68 | 42.69 | 105.08 | 37.43 | 54.89 |
| 3 | 26 | 548,864 | 36,396 | 1,137,156 | 270.58 | 110.11 | 223.52 | 100.41 | 72.62 |
| 3 | 74 | 1,249,280 | 42,972 | 3,911,512 | 553.53 | 172.09 | 525.60 | 154.44 | 126.46 |
| 3 | 138 | 2,379,776 | 54,000 | 8,629,409 | 1627.48 | 468.09 | 1373.03 | 468.09 | 230.04 |
| 3 | 266 | 4,870,144 | 81,468 | 20,998,457 | 2131.12 | 1048.18 | 2118.85 | 1035.76 | 670.76 |
| 4 | 10 | 348,160 | 34,752 | 410,564 | 144.36 | 26.64 | 144.36 | 26.63 | 26.89 |
| 4 | 26 | 544,768 | 36,324 | 1,141,320 | 199.15 | 44.84 | 199.12 | 44.84 | 52.04 |
| 4 | 74 | 1,257,472 | 43,296 | 3,921,562 | 559.76 | 123.58 | 559.56 | 123.53 | 110.36 |
| 4 | 138 | 2,387,968 | 54,552 | 8,639,341 | 943.82 | 225.32 | 943.80 | 225.31 | 222.27 |
| 4 | 266 | 4,878,336 | 77,364 | 21,022,379 | 2145.95 | 448.89 | 2136.53 | 448.25 | 476.90 |

## Simpler alternatives

The single current lookup gives each method 2,048 bytes and up to eight
items, including provenance. The dictionary and SQLite B-tree require
literal text and property. FTS5 matches a quoted term, so it also returns
the annex. Global chronology scans the newest evidence irrespective of
name. All use explicit endings, with no relevance learning. Exact methods
returned three correct rows out of three. FTS5 returned three out of four.
Chronology returned three correct rows at ten events and zero at all
larger sizes. Those controls operate on preassembled in-memory data. They
do not perform the independent audits, durable writes or historical
reconstruction performed by Nyx. The task does not measure answer quality
or retrieval across arbitrary question types.

SQL bytes refer to **one combined** in-memory SQLite database containing
the prejoined evidence, literal index and FTS5 representation. Dictionary
size is excluded. Times below are single-recall wall milliseconds except
the final process CPU column. The raw samples also give allocations,
returned counts, context bytes and per-control CPU times.

| Projector | Events | SQL bytes | Dictionary | SQLite | FTS5 | Chronology | Nyx | Nyx CPU |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 3 | 10 | 32,768 | 0.0221 | 0.0549 | 0.0640 | 0.0310 | 33.22 | 27.67 |
| 3 | 26 | 40,960 | 0.0404 | 0.0805 | 0.0781 | 0.0544 | 99.61 | 81.98 |
| 3 | 74 | 53,248 | 0.0289 | 0.0739 | 0.0917 | 0.0568 | 176.28 | 139.16 |
| 3 | 138 | 69,632 | 0.0306 | 0.0678 | 0.0974 | 0.0689 | 313.66 | 273.48 |
| 3 | 266 | 102,400 | 0.0297 | 0.0566 | 0.0825 | 0.0719 | 555.21 | 555.05 |
| 4 | 10 | 32,768 | 0.1070 | 0.0798 | 0.1098 | 0.0493 | 28.77 | 28.75 |
| 4 | 26 | 40,960 | 0.0303 | 0.0570 | 0.0673 | 0.0520 | 44.79 | 44.78 |
| 4 | 74 | 53,248 | 0.0208 | 0.0628 | 0.0886 | 0.0622 | 121.93 | 121.92 |
| 4 | 138 | 69,632 | 0.0315 | 0.0642 | 0.1133 | 0.0857 | 244.87 | 244.86 |
| 4 | 266 | 102,400 | 0.0300 | 0.0602 | 0.0922 | 0.0724 | 471.88 | 469.70 |

## Limits

Keep batch scope explicit. Combining different cutoffs, principals or
snapshots would invalidate this comparison. Verification still checks
complete history and discovery inventory. Neither an index hit nor a prior
audit certifies a later snapshot. The event ceiling, wire caps and bounded
display do not limit the worst-case CPU cost or RSS of every accepted
history. The largest sample is below both profile ceilings. Measure actual
workloads under separate storage, memory and timeout supervision before
considering adoption. There is no device, throughput or latency guarantee.
