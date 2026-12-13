# Harbor Loom synthetic timeline

Nyx and a small literal lookup with an explicit ending map agreed on every labelled row and every packed context at six publication prefixes. The map consumed transition targets from the input stream independently of Nyx and the labels. The simple control matched Nyx on this fixture. Bare literal and FTS5 searches kept returning ended candidates.

## Reproduction

Run the complete command at the end of this page from the repository root.

The run used Python 3.14.2 and SQLite 3.50.4 with FTS5. The script generates 14 ordinary events in a disposable store. It checks independent discovery verification, read-only connections, database fingerprints and transaction closure at each prefix. No external inputs or model calls enter the run.

## Fixed task and results

Retrieve every live candidate for exact mention `Harbor Loom` and property `reed.spacing`. Check full history separately. Two observations disagree, a correction targets only `a`, and two explicit expiries end `b` then `c`. Four other devices each contribute a mention and an observation between positions 5 and 13. One is `Harbor Loom Annex`, which the quoted FTS5 phrase also matches.

| Log position | Live IDs | Retained IDs | Live context from Nyx and literal with endings | Plain literal and FTS5 context |
|---:|---|---|---|---|
| 2 | a | — | a | a |
| 3 | a, b | — | a, b | a, b |
| 4 | b, c | a | b, c | a, b |
| 5 | c | a, b | c | a, b |
| 13 | c | a, b | c | a, b |
| 14 | — | a, b, c | — | a, b |

Each result is a sorted list of whole UTF-8 JSONL rows carrying mention text, scoped IDs, value and support event ID. History also checks the exact ending relation, target, event ID and position. The current-task context packs rows by candidate ID up to 400 bytes. Only two 162-byte target rows fit. Earlier IDs can therefore displace later corrections in the bare controls.

| Method | Exact history sets | Exact current sets | Exact packed sets | Correct / returned packed rows | Total packed bytes | Median ms | VM callbacks per sweep |
|---|---:|---:|---:|---:|---:|---:|---:|
| Literal | 2/6 | 2/6 | 2/6 | 4/11 | 1,782 | 0.074 | 278 |
| FTS5 | 2/6 | 2/6 | 2/6 | 4/11 | 1,782 | 0.100 | 672 |
| Literal with endings | 6/6 | 6/6 | 6/6 | 7/7 | 1,134 | 0.060 | 278 |
| Nyx | 6/6 | 6/6 | 6/6 | 7/7 | 1,134 | 26.333 | 55,102 |

Across prefixes there are 15 expected evidence rows and seven live rows, counting repetitions. Ignoring endings, literal returned all 15 evidence rows and FTS5 returned those 15 plus two extra rows. Both bare controls present everything as current. The ending map is a fixture-only dictionary for single-target transitions. It supplies no admission, integrity, dependency or recovery guarantees.

Timings pool three warm reads per prefix including transaction, lookup, history rendering and packing. Two additional untimed sweeps produced identical SQLite progress callback counts at interval one. These counts omit Python work and internal FTS costs. The controls use prejoined in-memory rows. Nyx uses a file-backed publication with association and candidate checks. Setup, verification and indexing are excluded. The shared machine was busy with tests. This single generated case cannot establish general latency, memory quality or model-token costs.

<details>
<summary>Repeat the independent timeline comparison</summary>

The input stream, expected labels and minimal ending dictionary are defined
separately. Run with the project Python in Bash. The output includes every
prefix, all raw sample times, evidence digests and pooled counts.

```bash
PYTHONPATH=.:src python -B - --projector-version 3 <<'PY'
"""Six labelled publication prefixes on a disposable weaving-workshop fixture.

From the project root, run with the root and src on PYTHONPATH, Python 3.14
and --projector-version 3. Writes JSON to stdout. Uses scripts.probe_retrieval
for the same literal/FTS5 controls and UTF-8 row format as the station probe.
"""

import argparse
from contextlib import closing
import json
from pathlib import Path
import platform
import sqlite3
from statistics import median
import tempfile
from time import perf_counter_ns

from nyx import discovery, discovery_index, events, ingestion, storage, writer
from scripts import probe_retrieval as probe
from scripts.verify_store import verify_discovery

TARGET, PROP = 'Harbor Loom', 'reed.spacing'
BUDGET, REPEATS = 400, 3
# Fixed labels, never consulted by a search or the input-side transition control.
# Prefix -> exact current candidates, candidate endings with event and position.
A = ('a', 'corrected_by', 'e04', 4)
B = ('b', 'expired_at', 'e05', 5)
C = ('c', 'expired_at', 'e14', 14)
LABELS = {
    2: ('a', ()),
    3: ('ab', ()),
    4: ('bc', (A,)),
    5: ('c', (A, B)),
    13: ('c', (A, B)),
    14: ('', (A, B, C)),
}
VALUES = {'a': ('6 mm', 'e02'), 'b': ('9 mm', 'e03'), 'c': ('8 mm', 'e04')}


def fixture():
    # Kind, equipment, candidate ID, value, explicit target of correction or expiry.
    yield 'mention', 0, None, TARGET, None
    yield 'record', 0, 'a', '6 mm', None
    yield 'record', 0, 'b', '9 mm', None
    yield 'correct', 0, 'c', '8 mm', 'a'
    yield 'expire', 0, None, None, 'b'
    for i, name in enumerate(('Harbor Loom Annex', 'Juniper Frame', 'Blue Spindle', 'Cedar Comb'), 1):
        yield 'mention', i, None, name, None
        yield 'record', i, f'x{i}', f'{i} mm', None
    yield 'expire', 0, None, None, 'c'


def submit(db, projector_version, pos, spec, names, rows, ended):
    kind, unit, cid, value, target = spec
    sid, mid, bid = f's{unit}', f'm{unit}', f'b{unit}'
    meta = dict(event_id=f'e{pos:02}', occurred_at=stamp(pos), source_class='direct_observation',
                source={'actor_id': 'synthetic-weaver', 'config': {}})
    if cid:
        claim = dict(subject_id=sid, mention_id=mid, belief_id=bid, property_id=PROP,
                     claim_candidate_id=cid, value=value)
        rows.append(dict(claim, event_id=meta['event_id'], text=names[mid]))
        claim['verifiability'] = 'externally_checkable'
    if kind == 'mention':
        names[mid] = value
        request = ingestion.prepare_mention(db, subject_id=sid, mention_id=mid,
                                            text=value, origin_type='observed', **meta)
    elif kind == 'record':
        request = ingestion.prepare_observation(db, claims=[claim], projector_version=projector_version, **meta)
    else:
        if kind == 'correct':
            event, relation = events.CORRECTION_APPENDED, 'corrected_by'
            payload = dict(claim=claim, targets=[target],
                           basis=dict(kind='stated_error', statement='Misread the spacing gauge.'))
        else:
            event, relation = events.CANDIDATE_EXPIRED, 'expired_at'
            payload = dict(belief_id=bid, targets=[target],
                           basis=dict(kind='stated', statement='Measurement window closed.'))
        request = writer.prepare_event(event_type=event, origin_type='observed', entity_refs=[sid],
                                       payload=payload, **meta)
        # A simple control that consumes the same explicit transition input.
        ended[target] = dict(target_candidate_id=target, event_id=meta['event_id'],
                             relation=relation, log_position=pos)
    ingestion.submit(db, request, stamp(pos), projector_version)


def stamp(pos):
    return f'2026-10-11T00:00:{pos:02}Z'


def expected(pos):
    live, previous = LABELS[pos]
    ends = {cid: dict(target_candidate_id=cid, relation=rel, event_id=eid, log_position=n)
            for cid, rel, eid, n in previous}
    for cid in live + ''.join(ends):
        value, event_id = VALUES[cid]
        data = dict(text=TARGET, subject_id='s0', mention_id='m0', belief_id='b0',
                    claim_candidate_id=cid, property_id=PROP, value=value, event_id=event_id)
        yield data, ends.get(cid)


def fetch_nyx(db, projector_version, pos):
    for hit in probe.pages(db, discovery.find_mention, projector_version=projector_version,
                           text=TARGET, mode='exact'):
        for belief in probe.pages(db, discovery.list_beliefs, projector_version=projector_version,
                                  subject_id=hit['subject_id'], property_id=PROP):
            result = probe.fresh(discovery.read_details(db, handle=belief['handle'],
                                                        projector_version=projector_version))
            if result['prefix']['log_position'] != pos:
                raise RuntimeError('unexpected publication prefix')
            for candidate, ending in ([(c, None) for c in result['live']] +
                                      [(r['candidate'], r['ending_relation']) for r in result['retained']]):
                state = {None: 'live', 'expired_at': 'expired', 'corrected_by': 'corrected'}
                if candidate['live_status'] != state[ending['relation'] if ending else None]:
                    raise RuntimeError('ending status disagrees with stored candidate')
                event_id, = candidate['supporting_events']
                fields = ('mention_id', 'subject_id', 'belief_id', 'property_id', 'claim_candidate_id', 'value')
                yield dict({k: candidate[k] for k in fields}, text=hit['text'], event_id=event_id), ending


def render(pairs):
    pairs = list(pairs)
    history = probe.lines(dict(r, ending_relation=end) for r, end in pairs)
    evidence = probe.lines(r for r, _ in pairs)
    current = probe.lines(r for r, end in pairs if end is None)
    return dict(history=history, evidence=evidence, current=current, context=probe.pack(current, BUDGET))


def observe(db, projector_version, method, pos, ended):
    def read():
        db.execute('BEGIN')
        try:
            if method == 'nyx':
                return render(fetch_nyx(db, projector_version, pos))
            plain = 'literal' if method == 'literal+endings' else method
            result = probe.baseline(db, plain, 'exact', TARGET, PROP)
            lookup = ended if method == 'literal+endings' else {}
            return render((r, lookup.get(r['claim_candidate_id'])) for r in result)
        finally:
            db.execute('ROLLBACK')

    first = read()
    times = []
    for _ in range(REPEATS):
        start = perf_counter_ns()
        again = read()
        times.append(perf_counter_ns() - start)
        if again != first:
            raise RuntimeError('repeat differed')
    count = 0

    def tick():
        nonlocal count
        count += 1
        return 0

    steps = []
    db.set_progress_handler(tick, 1)
    try:
        for _ in range(2):
            count = 0
            if read() != first:
                raise RuntimeError('instrumented read differed')
            steps.append(count)
    finally:
        db.set_progress_handler(None, 0)
    labels = render(expected(pos))
    scores = {k: probe.score(records, labels['current' if k == 'context' else k])
              for k, records in first.items()}
    return dict(**scores, samples_ns=times, vm_callbacks=steps)


def run(projector_version):
    results, rows, names, ended = {}, [], {}, {}
    methods = ('literal', 'fts5', 'literal+endings', 'nyx')
    with tempfile.TemporaryDirectory(prefix='loom-') as tmp:
        path = Path(tmp) / 'loom.sqlite'
        at = stamp(0)
        with closing(storage.init_db(path, create=True, indexed_projectors={projector_version}, clock=lambda: at)) as db:
            discovery_index.reconcile(db, as_of=at)
            for pos, event in enumerate(fixture(), 1):
                at = stamp(pos)
                submit(db, projector_version, pos, event, names, rows, ended)
                if pos not in LABELS:
                    continue
                if db.execute('PRAGMA wal_checkpoint(TRUNCATE)').fetchone() != (0, 0, 0):
                    raise RuntimeError('incomplete WAL checkpoint')
                if not verify_discovery(path, projector_version=projector_version)['ok']:
                    raise RuntimeError('independent verification failed')
                with closing(storage.open_readonly(path)) as reader, closing(sqlite3.connect(':memory:')) as ctl:
                    probe.controls(ctl, rows)
                    before = probe.fingerprint(path, reader, ctl)
                    results[pos] = {m: observe(reader if m == 'nyx' else ctl, projector_version, m, pos, ended)
                                    for m in methods}
                    if before != probe.fingerprint(path, reader, ctl):
                        raise RuntimeError('read changed a database')
    totals = {}
    for method in methods:
        checks = [case[method] for case in results.values()]
        total = dict(median_ns=median(t for r in checks for t in r['samples_ns']),
                     vm_callbacks=[sum(r['vm_callbacks'][i] for r in checks) for i in range(2)])
        for phase in ('history', 'evidence', 'current', 'context'):
            total[phase] = {k: sum(row[phase][k] for row in checks)
                            for k in ('correct', 'expected', 'returned', 'complete', 'utf8_bytes')}
        totals[method] = total
    return dict(projector=projector_version, python=platform.python_version(), sqlite=sqlite3.sqlite_version,
                labels=LABELS, context_bytes=BUDGET, events=pos, totals=totals, checkpoints=results)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--projector-version', choices=['3'], required=True)
    print(json.dumps(run(parser.parse_args().projector_version), indent=2))
PY
```

</details>
