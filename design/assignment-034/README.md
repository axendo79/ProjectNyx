# Assignment 034 — One ending map per historical view

[Agent reader](../../scripts/agent_memory.py) · [Forward reader](../../src/nyx/forward.py)
· [Tests](../../tests/test_replay_relation_work.py) · [Prior measurements](before.jsonl) · [New measurements](after.jsonl)

## Rationale

Loading a historical belief or named candidate reconstructed every
ending relation in the selected prefix each time. A verified read
or batch already has a single fixed replay. It can share a complete
map of its ending relations. It cannot share this map with another
request, publication or cutoff.

The view asks the original snapshot to walk the full recorded chain
on first use. An empty mapping counts as a completed walk. A failed
walk supplies no mapping. A missing belief or candidate still needs
no walk. The public snapshot reader continues to build a fresh map.
The private partition helper checks every candidate using the same
`validate_ending` function. Named results and retained rows receive
separate relation dictionaries. A repeated read of the same cached
result in one view still returns the same mutable object. No new
transaction, grade, automatic invalidation or cross-view cache is added.

## Checks

Two count regressions first showed twelve walks across two views. The
revised work check requires two. Six related isolation
and failure checks passed at that point. Repeat with
`python -B -m pytest -q tests/test_replay_relation_work.py`.

Independent 16-event histories on both projectors covered tied cutoffs
at 13 and 15, multi-target replacement at 16, corrections and expiry.
Exact, capped, preferred, prefix, named and sourced trace results matched
the parent. Historical walks changed from 8, 9 and 10 to one per view.
Live reads performed zero replay walks throughout. Candidate validation
counts stayed at 8, 9, 10 and 16 across those four cases. Tests also
covered interleaved cutoffs, missing nodes, interruption at the final
chain step, validation failure and mutation isolation in both directions.

## Measurements

Each row measures a fresh historical view, including reconstruction and
a single operation, inside an already verified transaction. Input rows
and write receipts supply the complete expected history. Both operations
must match the corresponding live output at that prefix. The digest
covers the operation's result, excluding the different live and replay
metadata. All twelve digests matched across versions. Recorded times
are median process CPU milliseconds over three calls. Peaks are separate
traced Python byte measurements. Raw files include elapsed times.

| Projector | Events | Operation | Old walks | New walks | Old CPU | New CPU | Old peak | New peak |
| --- | ---: | --- | ---: | ---: | ---: | ---: | ---: | ---: |
| 3 | 14 | history | 5 | 1 | 19.00 | 10.98 | 311,768 | 301,331 |
| 3 | 14 | trace | 8 | 1 | 15.90 | 11.38 | 280,712 | 254,708 |
| 3 | 30 | history | 13 | 1 | 42.66 | 27.28 | 692,936 | 635,256 |
| 3 | 30 | trace | 16 | 1 | 105.60 | 24.57 | 632,191 | 559,673 |
| 3 | 54 | history | 25 | 1 | 89.92 | 81.84 | 1,265,325 | 1,136,821 |
| 3 | 54 | trace | 28 | 1 | 83.44 | 77.96 | 1,159,260 | 1,024,638 |
| 4 | 14 | history | 5 | 1 | 13.18 | 12.39 | 317,448 | 307,155 |
| 4 | 14 | trace | 8 | 1 | 12.76 | 25.69 | 285,735 | 259,173 |
| 4 | 30 | history | 13 | 1 | 45.73 | 58.92 | 698,357 | 643,249 |
| 4 | 30 | trace | 16 | 1 | 45.67 | 38.19 | 638,564 | 569,180 |
| 4 | 54 | history | 25 | 1 | 70.23 | 125.28 | 1,276,878 | 1,146,750 |
| 4 | 54 | trace | 28 | 1 | 93.27 | 120.01 | 1,171,326 | 1,038,215 |

Every measured trace and historical result used fewer complete ending
walks and a lower traced peak. Four projector 4 timings increased.
Replay of the selected log and full opening verification still apply.
These are small Cloud fixtures on a shared host. They do not establish
end-to-end latency, device limits or a change in retrieval accuracy.

## Reproduce

From the root of each trusted checkout run this block using
`PYTHONPATH=.:src python -BS -` on Linux. Compare counts and digests
before comparing costs. The script uses only generated data and a test
clock. The separate measured calls use the ordinary constructor at the
selected inclusive cutoff. The observer wrapping the original method
runs only during counting.

```python
"""Run from a source checkout with PYTHONPATH=.:src. Use fresh synthetic databases."""
from contextlib import closing
from hashlib import sha256
from itertools import islice
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
import sqlite3
import sys

from nyx import forward, writer
from scripts import agent_memory as m, probe_agent_memory as fixture, probe_first_recall as study

original = fixture.inputs


def inputs(n, *_):
    yield from islice(original(0, False, True), 6)
    yield from study.inputs('wide', n)


def run(home, version, n):
    owner = m.identity('survey-bot', version)
    m.administer(home, owner, 'init')
    clock = [None]
    with closing(m.Service(home, owner, 'survey', writable=True)) as service, patch.object(
            writer, 'clock_now', lambda: clock[0]), patch.object(fixture, 'inputs', inputs):
        expected, events = fixture.populate(service, n, False, True, clock)
    result = dict(python=sys.version.split()[0], sqlite=sqlite3.sqlite_version,
                  version=version, subjects=n+1, events=events)
    with m.checked(home / m.DB, owner) as args:
        narrow = dict(fixture.QUERY, scope='history', max_items=32, max_bytes=32768)
        graph = {r['candidate_id']: [] for r in expected}
        graph['old'] = ['bad']
        graph['fix'] = ['temp']
        do = dict(history=lambda view: view.recall(**narrow),
                  trace=lambda view: view.trace(dependencies=graph, include_sources=True))
        gold = sorted(expected, key=lambda row: (row['mention_id'], row['candidate_id']))
        live = m.View(*args, version)
        if m.encode(fixture.unpack(do['history'](live))) != m.encode(gold):
            raise RuntimeError('expected rows differ')
        replay = m.View(*args, version, clock[0])
        if live.position != replay.position or live.position != events:
            raise RuntimeError('different cutoff')
        walk = forward.Snapshot.relations
        for label, operation in do.items():
            calls = []
            def observe(snapshot):
                calls.append(snapshot.log_position)
                return walk(snapshot)
            def query():
                view = m.View(*args, version, as_of=clock[0])
                if view.position != events or view.metadata['source'] != 'replay':
                    raise RuntimeError('unexpected replay position')
                return operation(view)
            wanted = m.encode(operation(live))
            with patch.object(forward.Snapshot, 'relations', observe):
                actual = m.encode(query())
            if wanted != actual or not calls or set(calls) != {events}:
                raise RuntimeError('history or evidence changed')
            result[label] = dict(walks=len(calls), digest=sha256(actual.encode()).hexdigest(),
                                 **study.measure(query, 3))
    return result


if __name__ == '__main__':
    for v in ('3','4'):
        for count in (4, 12, 24):
            with TemporaryDirectory() as tmp:
                print(m.encode(run(Path(tmp)/'trial', v, count)), flush=True)
```

## Offline package

Two builds at `da5ed454faff5144b442ba54aa33a1bf3496d09d` produced
identical 45-entry archives of 460,192 bytes. The
[offline check](../../examples/local/PACKAGE.md) passed before and
after the installed smoke test with both projectors on Cloud Linux.

- Archive SHA-256 `b59c8396fc8e0874c2d804499e90a30f04c41ef78e7b576ad714fba6578d5570`
- Checker SHA-256 `dcc3bf12db62b933a937f64c16b67186685c5a3778cfbb59f84db7dde05f5ab3`

## Validation and continuity

An independent resumption check used eight events per projector with
equal-text subjects, a multi-target correction, replacement and expiry.
Interleaved positions 8, 4, 6 and 8 matched the parent and the respective
live prefixes for recall and sourced traces. The combined workload used
four relation walks per projector, down from 33. A corrupted ending
position blocked three reads including an earlier cutoff.

- [Parent #67](https://github.com/axendo79/ProjectNyx/pull/67) at `5e93e0c6846b8ae5e24e760677a7fae8ce0e4968`.
  [Implementation](https://github.com/axendo79/ProjectNyx/commit/da5ed454faff5144b442ba54aa33a1bf3496d09d) on `codex/assignment-034`.
  [Draft review](https://github.com/axendo79/ProjectNyx/pulls?q=is%3Apr+head%3Acodex%2Fassignment-034).
- Cloud Linux, CPython 3.14.2, SQLite 3.50.4, pytest 9.2.0.
  Full `python -B -m pytest -q -rs` on the preserved pre-pause trial
  recorded 3026 passed, 9 skipped in 1036.85s (0:17:16). The nine existing skips cover one legacy recovery,
  four representation, two lineage and two legacy checkpoint cases.
  All source and test files matched. The 17 differences were
  documentation and measurement records.
- Earlier focused checks passed (377). A fresh branch run of the
  changed tests, documentation and packaging checks recorded 91 passed in 7.51s.
  The documentation checker reported zero failures with 80 baseline
  and 102 design items unchecked before the implementation commit.
- Worktree `/workspace/ProjectNyx-034`, common directory
  `/workspace/ProjectNyx/.git`. Cloud evidence, patch and Git bundle
  under `/workspace/work/resume/034`. Maintainer integration,
  authority markers and real device acceptance remain separate.
