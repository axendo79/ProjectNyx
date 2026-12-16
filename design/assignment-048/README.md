# Assignment 048 — Compare six retrieval methods on the same source queries

[Runner](../../scripts/intake_compare.py) · [Tests](../../tests/test_intake_compare.py)
· [Frozen sources and outcomes](../../tests/intake_collection.json) · [Raw observations](runs.jsonl)

## Reproduce

From a trusted checkout with CPython 3.14.2 run

```bash
python -IBS scripts/intake_compare.py
python -IBS scripts/intake_compare.py --method sqlite --method intake
python -B -m pytest -q tests/test_intake_compare.py
```

The first command emits six JSON lines in method order. Each method
runs in its own fresh process and disposable directory. Repeat three
times to reproduce the recorded layout. SQLite FTS5 can be unavailable.
Such an arm reports that reason without a score. There is no network,
scheduler, live model, private corpus or operational store.

The digest-pinned fixture is public synthetic development material.
An independent author prepared 13 literal and eight comparison cases
before the context implementation. The worker contains the fixture.
Retrieval methods receive snapshot names, ordered paths, bytes expressed
as UTF-8 strings and isolated queries. They receive no scorer labels,
expected answers or issue annotations. This is a visible test set.
Results are unsuitable for a general quality ranking.

## Controls and scope

- No memory always reports unavailable. It cannot earn a correct
  negative by returning nothing.
- A dictionary maps each collection and revision to ordered documents
  with decoded fields and declarations in memory.
- SQLite uses a file-backed table, `instr` and exact project/key
  predicates. FTS5 replaces literal candidate selection with quoted
  phrase matching followed by the same case-sensitive substring check.
  Both retain document identity and status in Python.
- Chronological retrieval searches the last two documents by fixture
  arrival among selected revisions. Older omitted documents prevent a
  complete response. The trial still builds the full index.
- The intake method captures every file revision in a separate
  [catalog](../assignment-041/README.md) and requests
  [bounded context](../assignment-047/README.md) with receipt pins.
  This measures a staging application. It does not exercise a projector
  or submit external statements to Nyx.

The nonempty controls share the field decoder and charge that work to
initialization. They implement a separate grammar for this fixture's
explicit lines. They neither verify original bytes on each lookup nor
offer equivalent durability, authentication, failure handling or replay.
The intake method writes the disposable source files, checks history
and reprojects selected bytes. Account for those extra obligations
before interpreting its costs.

The answer check requires exact ordered JSON types, occurrence count,
availability, completeness and difference flags. A normalized row
includes collection, revision, path, original digest, raw span and
kind/value. Literal values come from the query. The separate 047 checks
validate excerpts, field attribution and project citations. A correct
occurrence outside the prescribed prefix counts as retrieved but loses
the ordered task check. Missing and incorrect counts use multisets of
the full expected evidence. A fully delivered task additionally
requires a complete response. Four tasks explicitly expect incomplete
evidence or a result limit.

## Results on the fixed 21 tasks

| Method | Matched | Fully delivered | Correct of 28 | Missing | Incorrect | Normalized bytes |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| No memory | 0 | 0 | 0 | 28 | 0 | 1,575 |
| Dictionary | 21 | 17 | 24 | 4 | 0 | 4,209 |
| SQLite | 21 | 17 | 24 | 4 | 0 | 4,209 |
| FTS5 | 20 | 16 | 23 | 5 | 0 | 4,100 |
| Last two | 2 | 0 | 10 | 18 | 0 | 2,664 |
| Intake | 21 | 17 | 24 | 4 | 0 | 4,209 |

The dictionary and SQLite matched intake accuracy at lower retrieval
cost in this small sample. The limit of two on a six-hit query accounts
for all four missing occurrences in those three methods. The last-two
control delivered two genuine occurrences outside that prescribed
prefix. FTS5 failed to retrieve `prism-170` for the substring
`prism-17` and incorrectly claimed complete coverage. Successful
normalized comparison does not establish that complete responses fit a
model. The native intake payloads totaled 17,981 compact ASCII bytes.

### Observed costs

Each cell is the median of three fresh Cloud Linux processes per
method, CPython 3.14.2 and SQLite 3.50.4. Time is milliseconds.
First-pass elapsed and CPU columns sum the 21 individually timed
retrievals including normalized serialization. Repeat elapsed time
covers one identical pass. Setup includes the method's construction.
Scoring, fixture loading and worker launch are outside those intervals.

| Method | Setup | First pass | CPU | Repeat | Traced peak bytes | Database bytes |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| No memory | 0.005 | 0.121 | 0.130 | 0.085 | 5,538 | 0 |
| Dictionary | 0.888 | 0.304 | 0.324 | 0.133 | 7,365 | 0 |
| SQLite | 13.177 | 1.079 | 1.092 | 0.770 | 16,364 | 20,480 |
| FTS5 | 10.810 | 1.718 | 1.728 | 1.284 | 16,255 | 32,768 |
| Last two | 0.847 | 0.234 | 0.245 | 0.150 | 5,420 | 0 |
| Intake | 34.099 | 34.652 | 34.690 | 26.239 | 59,222 | 20,480 |

Traced peak measures allocations during a separate repeated pass,
excluding previously allocated data and native SQLite memory. Database
bytes exclude in-memory indexes and disposable source files. Another
untimed pass counts work with output equality required. Intake decoded
94 files and checked 94 blobs. SQL trace callbacks on the two control
connections counted 98 and 433 statements, including internals. The
intake arm has no SQL callback. All four passes agreed per method.
These observations warrant investigating explicit batch reuse with
unchanged snapshot isolation. They do not establish throughput,
independent human effort, real tokens or target-device performance.

## Failure cases and privacy

Review found type confusion between JSON numbers and booleans, shared
scope dictionaries, incorrect treatment of out-of-prefix occurrences,
and leaked SQLite connections after interrupted initialization.
Regressions cover all four. The logs contain method, fixture digest,
platform versions, task categories, scalar counts and timings. They omit
raw queries, paths, source labels, content, individual source hashes,
credentials and commands. The plan digest refers only to this public
fixture. Unknown token and effort measurements stay null. No external
measurement contract or rate is adopted.

## Validation and continuity

- [Parent #81](https://github.com/axendo79/ProjectNyx/pull/81) at `dfed53ac2fb0c303aae618368327ec1340e09be5`.
  [Implementation](https://github.com/axendo79/ProjectNyx/commit/ada0a9ed4686f64dd9a75a02b259569fb1ba7fb3) on `codex/assignment-048`.
  [Draft review](https://github.com/axendo79/ProjectNyx/pulls?q=is%3Apr+head%3Acodex%2Fassignment-048).
- Cloud Linux with CPython 3.14.2, SQLite 3.50.4 and pytest 9.2.0.
  Focused checks recorded 196 passed in 9.19s. Full
  `python -B -m pytest -q -rs` recorded 3267 passed, 9 skipped in 554.23s (0:09:14).
  One legacy recovery, four representation, two lineage and two legacy
  checkpoint cases remained skipped. The cumulative validation checkout at [044 review](https://github.com/axendo79/ProjectNyx/commit/66309c44349bd9a31df7af3af04bc32c38f2bc14) plus
  the portability fix and ordered implementation patches had identical source. The new explicit LF fixture yields the same Linux bytes and was checked separately with CRLF before branch validation.
  Its 11 differences were documentation and measurement files.
  The fresh branch check recorded 283 passed in 15.52s
- `python -B scripts/check_docs.py --fix-none --quiet` reported zero
  failures with 80 baseline items and 102 design items unchecked before
  implementation commit. Normal repository hooks apply.
- Worktree `/workspace/ProjectNyx-048`, common Git directory
  `/workspace/ProjectNyx/.git`. The Cloud ledger, checksums, patch,
  full-history bundle and validation logs are in `/workspace/work/resume`
  under `048`. Authority and integration decisions remain separate.
