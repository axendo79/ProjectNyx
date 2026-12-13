# When does an old reading reach the agent?

In these public synthetic histories, exact SQLite, the dictionary and the
verified Nyx client recovered all three live readings and both endings. **The
two simpler exact controls were much faster.** All three lost the old
reading from the default 840-byte context. A caller that already knew the
ID could put it first, at the cost of displacing another reading. There is
no learned ranking, retention rule or claim about real memory quality here.

[Retrieval samples](retrieval.jsonl) · [Audit samples](audits.jsonl) ·
[Probe source](../../scripts/probe_agent_memory.py) · [Client guide](../../examples/AGENT_MEMORY.md)

## Reproduce

Run from this checkout with Python 3.14.2, SQLite 3.50.4 including FTS5,
and no external services. These commands print one JSON object per fresh
worker. Times, memory and storage can vary. The measured Linux Cloud host
was shared with validation jobs. Three warm repetitions give descriptive
medians, with no statistical or hardware guarantees.

```bash
for p in 3 4
do
  probe=(python -IB scripts/probe_agent_memory.py --projector-version "$p" --repeat 3)
  "${probe[@]}" --distractors 0 8 32 64 128
  "${probe[@]}" --distractors 8 --late
  "${probe[@]}" --distractors 8 --first
  "${probe[@]}" --audit 16 48 96
done
```

The fixture uses a deterministic clock only during synthetic ingestion.
At the pier, `old` says 5 m. A different reading of 50 m is corrected
to 7 m and a temporary 2 m reading expires. The correction leaves 5 m
in disagreement with 7 m. A dock with the same name reports 3 m.
A neighboring “Harbor Annex” reports 9 m. Each unrelated beacon adds
one mention and one claim. There are no accesses to boost `old` during
ingestion. Its ID is supplied externally in the preferred arm.

The task asks for exact “Harbor” and property `depth` across both subjects.
Live labels fix the three IDs, subjects, values and establishing events
independently. The two endings fix the relation and ending event. The
input-side dictionary builds full expected rows from the event stream and
uses writer receipts for provenance, including hashes. These shared
receipts help check output consistency. They cannot independently validate
hash computation. An exact live result also requires matching complete rows
and cardinality. Retained rows are compared in full, including multiplicity.
The `target` flag requires a matching full row for `old`. Status, source or
value substitutions lose credit.

Every control uses the same explicit transitions. The dictionary and
in-memory SQLite index use literal keys. SQLite FTS5 uses a quoted
`unicode61` term without an exact-name postfilter. Global chronology
returns the entire stream in newest-support order. These last two
deliberately test different selection rules. All controls exclude ended
rows from live display. Nyx reads the full verified matching history.
Its timing includes audit, transaction, enumeration, detail retrieval,
serialization and JSON decoding. The in-memory controls have no equivalent
audit or durability costs. Build, ingestion and recovery time are excluded.
A separate timing packs already retrieved live rows for **each** method.
Adding these two numbers would count some Nyx rendering work twice.

## Context pressure

At 138 events with the pier group first in time and last among homonyms,
the two projectors gave the same counts. The timing columns below are for
projector 3. The three budget columns count correct distinct full rows out
of three after packing. “Live” counts everything retrieved before packing,
including irrelevant rows.

| Method | Live | 520 B | 840 B | 2048 B | Bytes used at 840 | Lookup ms | Pack ms at 840 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Dictionary | 3 | 1 | 2 | 3 | 814 | 0.0024 | 0.0292 |
| SQLite | 3 | 1 | 2 | 3 | 814 | 0.0418 | 0.0257 |
| FTS5 | 4 | 1 | 1 | 3 | 834 | 0.0670 | 0.0274 |
| Chronological | 68 | 0 | 0 | 0 | 443 | 0.0090 | 0.0210 |
| Nyx | 3 | 1 | 2 | 3 | 814 | 205.4336 | 0.0269 |

FTS5 also returned the annex. Its 2048-byte context included an extra row.
Global chronology spent the budget on beacons. The default literal order
used mention ID then candidate ID for this fixture. At 840 bytes it dropped
the old 5 m reading. Reporting only 7 m for the pier would hide disagreement.
The client discloses truncation and the mock adapter abstains.

At 26 events, changing only mention order with `--first` brought `old` into
the 840-byte exact context. Moving the pier group to the end with `--late`
did so for recent display and global chronology. At 520 bytes all five
methods could show `old` when given its ID first. Reversing the designation
to the dock hid it again. This measures sensitivity to known priorities.
It says nothing about discovering importance or obtaining the right ID
from a paraphrase. An absent ID, relevance, model correctness and recall
on private data are outside this comparison.

## Growth and repeated work

Each row uses a separate process and a checkpointed database. “Python”
is peak traced allocation during a separate verified history recall.
“RSS” is the Linux worker high-water mark through generation, controls,
timing and allocation tracing, sampled before recovery. It includes
interpreter and SQLite overhead. Database bytes exclude WAL, temporary
files and archives. “Read” is the history lookup above. “Pack” is the
840-byte natural display. “Separate” and “Batch” both request the same
live context three times. Batch shares a single verified snapshot, match
list and detail reads within that request. Results are compared before
timings are accepted. Three identical queries are favorable to reuse.

| Projector | Events | DB bytes | Python bytes | RSS KiB | Read ms | Pack ms | Separate ms | Batch ms |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 3 | 10 | 348,160 | 401,220 | 33,796 | 21.69 | 0.0281 | 71.81 | 23.85 |
| 3 | 26 | 548,864 | 1,168,126 | 34,696 | 42.08 | 0.0273 | 116.87 | 43.62 |
| 3 | 74 | 1,249,280 | 4,064,294 | 42,384 | 118.56 | 0.0164 | 373.06 | 116.33 |
| 3 | 138 | 2,379,776 | 8,620,119 | 51,540 | 205.43 | 0.0269 | 616.89 | 210.62 |
| 3 | 266 | 4,870,144 | 20,990,848 | 76,556 | 464.97 | 0.0260 | 1206.07 | 451.43 |
| 4 | 10 | 348,160 | 404,076 | 33,864 | 20.81 | 0.0259 | 61.83 | 20.89 |
| 4 | 26 | 544,768 | 1,174,483 | 35,180 | 43.29 | 0.0277 | 134.37 | 43.30 |
| 4 | 74 | 1,257,472 | 4,075,589 | 42,352 | 107.75 | 0.0271 | 327.45 | 115.26 |
| 4 | 138 | 2,387,968 | 8,633,536 | 51,480 | 251.91 | 0.0276 | 660.68 | 239.56 |
| 4 | 266 | 4,878,336 | 20,485,974 | 75,320 | 465.47 | 0.0259 | 1458.35 | 544.00 |

The read phase checked database SHA-256 and absence of nonempty WAL after
close. A new process then read **every** candidate by two prefixes, checked
the old recording cutoff and enumerated sessions. The probe compared
the complete candidate multiset with generated rows. A fresh archive,
restoration into a sibling directory, explicit recovery and another
process reproduced all four responses in each history. The largest stores
had 266 events and 134 candidates each. The crash tests separately cover a
pending append and a retry that must leave the publication unchanged.

## Historical verification

An independent instrumented 64-event projector 3 transition chain at the
parent commit found 27 SQL statements and two committed-node reads for
one mention lookup. Retrieving detail used 2,533 statements, 65 snapshot
loads, 129 schema metadata validations, 1,425 node reads covering 254 keys
and 63 candidate-relation checks. Full independent reconstruction visited
4,158 replay and 4,101 inventory members. The map hash calls processed
11,971,365 bytes with 432,706 unique preimage bytes. This suggests
repeated work. A fresh membership lookup alone cannot certify completeness.

The isolated single-threaded trial temporarily wraps the verifier's
digest function in the worker. It reuses SHA-256 only for identical
canonical map leaf or branch bytes up to 4,096 bytes. An audit-local LRU
holds up to 256 entries shared by replay and inventory. One MiB bounds raw
keys alone. Every serialization, member visit, map reconstruction, historical
root and integrity check remains. No result or assertion is cached. Each
trial alternates the timed order after warmup and checks complete reports
against the stock verifier. On fresh copies it deletes the earliest
superseded belief header or alters mention bytes without changing row
count. Both paths rejected both mutations, with identical reports.

| Projector | Events | Rebuilt roots | Cache hits | Misses | Stock CPU ms | Trial CPU ms |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| 3 | 16 | 36 | 817 | 164 | 35.026 | 35.044 |
| 3 | 48 | 100 | 7,331 | 1,746 | 220.738 | 226.793 |
| 3 | 96 | 196 | 12,809 | 23,772 | 880.166 | 922.893 |
| 4 | 16 | 36 | 817 | 164 | 36.191 | 39.338 |
| 4 | 48 | 100 | 7,266 | 1,811 | 256.812 | 287.633 |
| 4 | 96 | 196 | 12,616 | 23,965 | 857.488 | 971.067 |

The prototype lost in all six samples, with almost equal times in the
smallest projector 3 case. It still serializes every map and pays for cache
lookups and evictions. **Keep the existing verifier.** The trial changes
neither normal service behavior nor the independent verifier source.
