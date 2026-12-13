# What the bounded checks showed

These results describe disposable fixtures in Cloud with Python 3.14.2 and
SQLite 3.50.4. They establish neither production throughput nor general
memory quality. Workloads ran alongside validation jobs. No live model,
private corpus or held-out evaluation was used.

## Historical verification

[PR 29](https://github.com/axendo79/ProjectNyx/pull/29) at
`c933dbe08e8caa2dd0d7f336b6e8b0b274918e5a` identified repeated full
Merkle construction in replay **and** retained-root checking. Its prototype
and reverse dependency index remain outside this branch.

The new [verifier](../../scripts/verify_store.py) still starts with every
logical member on every rebuild. Sort the 256-bit key routes. Within a
sorted interval, the first differing bit of the two extremes is the first
possible split for the whole interval. Binary search partitions that bit
into zero and one. Recursing yields the canonical compressed tree, rejects
a collision between distinct keys and hashes each final branch once. An
empty interval at the root uses the existing empty digest. The verifier
receives no previous root, production insertion path or stored branch
as an answer. Both reconstruction sites use this algorithm.

At 128 distinct keys the deterministic [tests](../../tests/test_full_map_audit.py)
count 128 leaf and 127 branch hashes. Production insertion and proof checking
also carry the already computed route through one operation. The insertion
test fell from 905 route calls to 129 across 128 inserts and one replacement.
The storage format, reduction order, validation schedule, Merkle preimages,
retained inventory and transition predicate are unchanged.

### Matched inputs

[Probe](../../scripts/probe_deep_history.py) output records event tip, inventory
and SHA-256 of canonical report JSON excluding only the temporary path.
Compare those first. Generate fixed IDs, one mention, second-spaced times
and 200-byte values. Projector 2 either concentrates observations on one
belief or starts a new belief every five observations. Projector 3 runs
a replacement chain on one belief. These trials use the low-level append
and publication APIs with discovery explicitly disabled.

```bash
python scripts/probe_deep_history.py --sizes 32 96 192
python scripts/probe_deep_history.py --sizes 384 --shapes concentrated
```

To compare with the accepted pin, copy this same probe to a separate scratch
directory outside both source trees. In each checkout use a clean interpreter
with `PYTHONPATH="$PWD:$PWD/src"` and run the external copy. Check that
`nyx.__file__` and `scripts.verify_store.__file__` resolve inside that checkout.
Run timings separately on an idle host before making any capacity decision.

All ten matched wall-clock trials produced identical report digests, event
tips and inventories. The [receipts](deep-history.jsonl) store pairs in
accepted candidate, Assignment 002 order. Verification includes opening
the database through the end of the audit. Append plus publication is the
median of the last 64 operations, or all operations at smaller sizes.

| Shape | Events | Verify before (s) | Verify after (s) | Append before (ms) | Append after (ms) |
| --- | ---: | ---: | ---: | ---: | ---: |
| Concentrated | 96 | 2.55 | 1.03 | 8.37 | 8.78 |
| Concentrated | 192 | 10.72 | 4.89 | 7.80 | 33.35 |
| Concentrated | 384 | 72.83 | 29.39 | 10.73 | 17.43 |
| Spread | 192 | 0.70 | 0.48 | 17.13 | 10.84 |
| Transitions | 96 | 2.21 | 3.54 | 30.51 | 107.41 |
| Transitions | 192 | 15.33 | 11.07 | 57.30 | 131.93 |

The 384-event audit rebuilt 772 distinct roots with 6,834 retained nodes
and 384 lineage headers. Inputs across increasing prefixes can still grow
quadratically. Materializing and sorting a full map also needs transient
memory. Some wall times worsened. These single samples under variable
contention do not establish an append improvement, a memory bound or a
solution to the full R9 scan.

### Follow-up using process CPU time

A second run used `time.process_time` at the same boundaries. The six extra
lines marked `clock=process_time` in the receipts again matched every
non-timing field. The separate `whole_wall_s` field includes construction,
append, publication, verification and cleanup. Run the same external probe
in both checkouts, using a new Python process per checkout. With the copy
named `probe.py` in a scratch directory, set `PROBE_DIR` to that directory.

```bash
PYTHONPATH="$PWD:$PWD/src:$PROBE_DIR" python -B - <<'PY'
import json
import time
import probe
probe.perf_counter = time.process_time
for shape, size in [('spread', 192), ('transitions', 192), ('concentrated', 96),
                    ('concentrated', 192), ('concentrated', 384), ('concentrated', 1000)]:
    start = time.perf_counter()
    row = probe.sample(shape, size)
    row['whole_wall_s'] = time.perf_counter() - start
    row['clock'] = 'process_time'
    print(json.dumps(row), flush=True)
PY
```

| Shape | Events | Verify before (CPU s) | Verify after (CPU s) | Append before (CPU ms) | Append after (CPU ms) |
| --- | ---: | ---: | ---: | ---: | ---: |
| Spread | 192 | 1.63 | 0.38 | 20.41 | 9.61 |
| Transitions | 192 | 20.70 | 4.41 | 99.33 | 66.91 |
| Concentrated | 96 | 5.76 | 0.91 | 17.85 | 6.66 |
| Concentrated | 192 | 16.76 | 4.56 | 13.11 | 9.18 |
| Concentrated | 384 | 73.57 | 16.41 | 22.23 | 7.16 |
| Concentrated | 1,000 | 480.01 | 135.26 | 9.54 | 16.99 |

At 1,000 events both runs retained 20,655 nodes, checked 1,000 lineage
headers and reconstructed 2,004 distinct roots. The report digest was
`4f76ff7001545075703efceb165cdf878d90706ab205a5fd9163c0817238c4e7`.
Load, available CPU frequency and cache state varied. CPU seconds exclude
waiting for a processor but still depend on the machine and competing jobs.
The 1,000-event append median increased. Investigate this separately with
repeated interleaved trials on a quiet host before drawing conclusions.
No extrapolation to 10,000 events or operational data follows.

### Alternating the same final 64 appends

To examine the increase, generate the same concentrated history at the
accepted pin through event 936. For each trial, use SQLite backup to create
a fresh copy, open with explicit empty index enrollment and submit events
937–1,000 from the same generated sequence. Time each
`safe_append_event` plus `materialize_pending` pair on projector 2 with
`process_time_ns` and `perf_counter_ns`. Check one publication per event
and the final tip. Checkpoint with TRUNCATE, close, then hash the main
file. Alternate which implementation runs first. These are per-trial
medians in milliseconds, excluding store setup.

| Pair | First | CPU before | CPU after | Wall before | Wall after |
| ---: | --- | ---: | ---: | ---: | ---: |
| 1 | Pin | 16.128 | 10.904 | 20.845 | 12.986 |
| 2 | Branch | 11.144 | 12.905 | 13.417 | 16.294 |
| 3 | Pin | 15.975 | 11.089 | 21.110 | 14.218 |
| 4 | Branch | 16.895 | 10.969 | 21.584 | 14.358 |
| 5 | Pin | 12.843 | 9.778 | 16.417 | 12.058 |
| 6 | Branch | 9.049 | 9.568 | 11.047 | 12.319 |

All twelve final files matched byte-for-byte by SHA-256
`fee0f384b289a8ac2e075f04480aa27e2e2b541f00ca511740961f71ff80c0d5`.
The median of the six CPU medians was 14.41 ms at the pin and 10.94 ms
on the branch. Two pairs were slower on the branch. The change in direction
between runs makes a general append speed claim unwarranted.

## Independent verification

A separate reviewer compared the entire report, including failures, skips,
freshness and counts, against the accepted verifier on the same temporary
database. The reviewer also ran the frozen checkout separately. Production
projection, reduction, typed snapshot reads, discovery membership and strict
payload decoding were blocked as verifier dependencies. All 876 reports
and 366 per-prefix comparisons agreed. A further strict-only comparison
added 106 reports and 24 prefixes. Replay comparisons included records,
history and relations after each append.

To repeat the coverage, start with
[the replay generator](../../scripts/replay_campaign.py) for versions 0–3,
seeds 0, 17 and 902467, 24 events apiece including genesis checks. Use
the [mutation cases](../../scripts/mutation_campaign.py) on separate copies
of seed 17 with 12 events. For version 4 convert version 3 requests from
seed 17 at depth 24 with the strict request fixture. Exercise both a fully
strict log and one with three legacy entries followed by strict writes.
Check pending and published views, canonical multi-target expiry, a 48-event
concentrated log with periodic multi-claim observations and historical
headers. For each version 4 campaign enumerate the 105 cases with
`mutation_campaign.cases(path, '3')` to include committed and relation
tables. Apply `mutate(copy, '4', case)` on fresh copies and run
`verify_discovery(copy, projector_version='4')` with 4 enrolled. For the
mixed history compare the affected table's row multisets for projectors
3 and 4 separately against the source. The 19 cases outside the selected
projector changed rows originally belonging to 3 and left 4 unchanged.
Version 3 never interprets the strict suffix.

| Campaign | Detected by both | Unchanged logical controls | Outside selected projector only | Other accepted changes |
| --- | ---: | ---: | ---: | ---: |
| 0–3 | 331 | 66 | 0 | 10 |
| Strict 4 | 90 | 14 | 0 | 1 |
| Mixed, selecting 4 | 76 | 9 | 19 | 1 |

All seven additional checks failed closed in both verifiers. They covered a
duplicate key, payload BLOB, missing access path, missing readiness, missing
mention, equal-count association substitution and missing historical header.
The ten known cases concern reserved payload metadata, legacy checkpoint
absence and clocks outside the audit basis. Both version 4 residuals concern
`canonical_entity_id`. See [GAPS](../../GAPS.md) for authority limits.
Unselected rows require their own eligible audit. Equivalence preserves
the existing limits of detection.

Three sequences of 399 insertions, replacements and deletions matched the
pinned roots, 6,191 encoded node writes and 2,394 proof checks. Three
artificial routing patterns traversed all 256 decisions in forward,
reverse and shuffled order. Tests also covered malformed keys and collisions.

## Public controls before generated retrieval

The [public ADR survey](../../tests/fixtures/adr_reports/survey.json) pins
`a30e94acf0ef86f881a7d68b9d950aa3a6740656`. The control repeated the
Assignment 001 counts. Git blob identities matched for 92 revisions and
253 extracted fields matched the UTF-8 byte spans. Count each revision
once per cue. The field column excludes titles. Token hits in body prose
are insufficient to establish what a status field says.

| Cue | Exact substring | FTS5 token | Symmetric difference | Status or implementation substring |
| --- | ---: | ---: | ---: | ---: |
| Accepted | 74 | 92 | 18 | 71 |
| Proposed | 18 | 27 | 9 | 16 |
| None | 29 | 40 | 11 | 17 |
| Implemented | 13 | 33 | 30 | 8 |

<details>
<summary>Repeat the public calibration offline in a full checkout</summary>

```bash
PYTHONPATH=src python -B - <<'PY'
"""Offline control counts over the public ADR 0031 survey. Run from repo root."""
import hashlib
import json
from pathlib import Path
import sqlite3
import subprocess

from nyx.adr_literals import extract_literals

survey = json.loads(Path("tests/fixtures/adr_reports/survey.json").read_bytes())
assert survey["baseline"] == "a30e94acf0ef86f881a7d68b9d950aa3a6740656"
db = sqlite3.connect(":memory:")
db.execute("CREATE VIRTUAL TABLE corpus USING fts5(body)")
fields = []
blobs = []
for index, revision in enumerate(survey["revisions"], 1):
    blob = revision["blob"]
    raw = subprocess.check_output(["git", "cat-file", "blob", blob])
    assert hashlib.sha1(b"blob %d\0" % len(raw) + raw).hexdigest() == blob
    blobs.append(raw)
    db.execute("INSERT INTO corpus(rowid, body) VALUES (?, ?)", (index, raw.decode()))
    for field in extract_literals(raw):
        loc = field["location"]
        assert raw[loc["start_byte"]:loc["end_byte"]].decode() == field["value"]
        fields.append((index, field["property_id"], field["value"]))
assert (len(blobs), len(fields)) == (92, 253)
print("verified blobs", len(blobs), "literal spans", len(fields))
for word in ("Accepted", "Proposed", "None", "Implemented"):
    exact = {i for i, raw in enumerate(blobs, 1) if word.encode() in raw}
    fts = {i for i, in db.execute("SELECT rowid FROM corpus WHERE corpus MATCH ?", (word,))}
    declared = {i for i, prop, value in fields if prop != "adr.title.literal" and word in value}
    assert declared <= exact
    print(word, "literal substring", len(exact), "fts5 token", len(fts),
          "symmetric difference", len(exact ^ fts), "status/implementation substring", len(declared))
db.close()
PY
```

</details>

## Literal lookup and packed context

Run the [comparison](../../scripts/probe_retrieval.py) in a source checkout.

```bash
for n in 0 8 32
do
    python -I -B scripts/probe_retrieval.py --projector-version 3 --distractors "$n" --repeat 5 --budget 512
done
python -I -B scripts/probe_retrieval.py --projector-version 3 --distractors 8 --repeat 5 --budget 2048
```

Eight predeclared tasks use homonyms, property scope, a prefix, NFC/NFD,
literal punctuation, absence, an interior token and a case variant. The
last two are deliberately beyond Nyx literal matching. One station has
two disagreeing candidates. The fixture prescribes the expected evidence
independently of the engines. A match requires the entire compact evidence
row including the source event ID. It does not score a generated answer
or full provenance rendering.

Nyx enumerates mention and belief pages and reads details inside a single
read transaction. SQLite controls query prejoined in-memory rows using
binary equality/range or an FTS5 unicode61 phrase. The controls have no
publication, lineage or source checks. Each method sorts by candidate ID
solely to pack identical JSONL representations. Stop before the first row
that will not fit. Count UTF-8 bytes including line feeds. The limit applies
per task. Precision and recall pool returned rows across tasks. A complete
task requires exactly the labelled rows, including the empty case.

### Eight distractors, 46 events and 17 expected rows across eight tasks

| Method | Correct / returned | Complete | Bytes | Packed correct / returned | Packed complete | Packed bytes |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Binary SQLite | 11 / 11 | 6 / 8 | 2,023 | 8 / 8 | 4 / 8 | 1,467 |
| FTS5 | 17 / 19 | 6 / 8 | 3,503 | 12 / 14 | 2 / 8 | 2,575 |
| Nyx | 11 / 11 | 6 / 8 | 2,023 | 8 / 8 | 4 / 8 | 1,467 |

At 512 bytes per task Nyx recall fell from 11/17 to 8/17. FTS5 found
the two nonliteral cues and matched extra rows for Unicode and punctuation.
It retained 12/17 relevant rows under the same budget, with two extra rows.
At 2,048 bytes all methods fit their entire output. Exact match and Nyx
agreed across all display budgets and unrelated volumes. Exhaustive retrieval
and compact rendering can fail in different ways.

| Method | Warm median at 46 events (ms) | VM callbacks at 22 events | At 46 | At 118 |
| --- | ---: | ---: | ---: | ---: |
| Binary SQLite | 0.018 | 270 | 270 | 270 |
| FTS5 | 0.046 | 2,228 | 2,228 | 2,228 |
| Nyx | 10.618 | 67,735 | 69,535 | 73,090 |

The median pools five timed reads of each task after warmup. Each read
repeats retrieval and rendering. One extra untimed pass counts SQLite
progress callbacks at interval one, summed over the eight tasks. These
approximate repeated SQLite work and exclude Python work. The benchmark
checks query-only mode, unchanged serialized data, WAL contents, transaction
release and change counts. The [raw samples](retrieval.jsonl) follow task
order in the script. `full_counts` and `packed_counts` count correct rows
per task. The table also counts extra rows in its returned totals.
Digest columns hash compact JSON arrays of per-task
SHA-256 values. Output stayed stable across 0, 8 and 32 unrelated labels.
Timing varied with load. This comparison confers no latency guarantee.

The [burial test](../../tests/test_probe_retrieval.py) separately inserts
the designated record first and sorts its mention last among twelve equal
labels. Page sizes 1, 5 and 12 recovered each ID exactly once. Ordered
enumeration can still leave the target off the first page.

## Corrections under a display budget

An independent [weaving workshop timeline](timeline.md) took 14 events
through six checkpoints. For the current task Nyx and a simple literal
lookup with an explicit dictionary of endings both returned all seven
expected rows in 1,134 bytes total across the six 400-byte contexts. Raw
literal and full-text searches each packed four correct rows out of eleven
returned. Older observations displaced the later correction. The small
dictionary also ran much faster here. It consumed the same explicit targets
and had no publication, validation or recovery obligations. These results
support testing a simple transition-aware control in any future study.
