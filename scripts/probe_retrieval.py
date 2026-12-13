"""Offline synthetic retrieval diagnostic. No external input, model, or usage writes.

Each task declares intended evidence independently of the search engines. Two
tasks intentionally ask for interior tokens or different casing, beyond Nyx's
literal contract. No candidate is an authoritative answer. All engines receive
the same text, mode and property. SQLite controls are in memory, prejoined and
do not check publication or provenance. Timings describe these distinct
execution paths. FTS matches unicode61 phrases without ranking or semantic search.
"""

import argparse
from contextlib import closing
from functools import partial
import hashlib
import json
from pathlib import Path
import platform
import sqlite3
from statistics import median
import sys
import tempfile
from time import perf_counter_ns

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'src'))
from nyx import discovery, discovery_index, ingestion, storage

AT = '2026-10-10T12:00:00Z'
SOURCE = dict(source={'actor_id': 'fixture', 'config': {}},
              source_class='direct_observation', occurred_at=AT)
# Task, lookup mode, cue, property, expected subject numbers. Labels repeat
# across scopes. A subject may have multiple observations for one property.
TASKS = (
    ('homonyms', 'exact', 'Station Orbit', 'reading', (0, 1)),
    ('property', 'exact', 'Station Orbit', 'unit', (0, 1)),
    ('prefix', 'prefix', 'Station O', 'reading', (0, 1, 2)),
    ('unicode', 'exact', 'Café 🛰', 'reading', (3,)),
    ('punctuation', 'exact', 'Gauge %_4', 'reading', (5,)),
    ('absent', 'exact', 'Outpost K', 'reading', ()),
    ('interior_token', 'exact', 'Orbit', 'reading', (0, 1)),
    ('case_variant', 'exact', 'station orbit', 'reading', (0, 1)),
)


def fixture(distractors):
    labels = ['Station Orbit', 'Station Orbit', 'Station Oak', 'Café 🛰',
              'Cafe\u0301 🛰', 'Gauge %_4', 'Gauge 4']
    labels += [f'Station East {n:04}' for n in range(distractors)]
    for n, text in enumerate(labels):
        sid, mid = f's{n:04}', f'm{n:04}'
        values = [('reading', f'{n + 17}°'), ('unit', '°C')]
        if n == 0:
            values.append(('reading', '19°'))  # Preserve the disagreement.
        for i, (prop, value) in enumerate(values):
            yield dict(text=text, mention_id=mid, subject_id=sid,
                       belief_id=f'b{n:04}-{prop}', property_id=prop,
                       claim_candidate_id=f'c{n:04}-{i}', value=value,
                       event_id=f'e{n:04}-{i}')


def populate(path, rows, projector_version):
    with closing(storage.init_db(path, create=True, indexed_projectors={projector_version},
                                 clock=lambda: AT)) as db:
        discovery_index.reconcile(db, as_of=AT)
        seen = set()
        for row in rows:
            mid = row['mention_id']
            if mid not in seen:
                request = ingestion.prepare_mention(
                    db, mention_id=mid, subject_id=row['subject_id'], text=row['text'],
                    origin_type='observed', event_id='record-' + mid, **SOURCE)
                ingestion.submit(db, request, AT, projector_version)
                seen.add(mid)
            claim = dict(row, verifiability='externally_checkable')
            event_id = claim.pop('event_id')
            del claim['text']
            request = ingestion.prepare_observation(
                db, claims=[claim], event_id=event_id, projector_version=projector_version, **SOURCE)
            ingestion.submit(db, request, AT, projector_version)
        if db.execute('SELECT count(*) FROM events').fetchone()[0] != len(rows) + len(seen):
            raise RuntimeError('unexpected event count')
        if db.execute('PRAGMA wal_checkpoint(TRUNCATE)').fetchone() != (0, 0, 0):
            raise RuntimeError('incomplete checkpoint')


def controls(db, rows):
    db.execute('CREATE TABLE evidence(text, mention_id, subject_id, belief_id, property_id, '
               'claim_candidate_id, value, event_id)')
    db.execute('CREATE INDEX literal ON evidence(property_id, text)')
    db.execute("CREATE VIRTUAL TABLE terms USING fts5(text, tokenize='unicode61')")
    fields = [field[0] for field in db.execute('SELECT * FROM evidence').description]
    db.executemany('INSERT INTO evidence VALUES (?,?,?,?,?,?,?,?)',
                   [[r[k] for k in fields] for r in rows])
    db.execute('INSERT INTO terms(rowid,text) SELECT rowid,text FROM evidence')
    db.commit()
    db.execute('PRAGMA query_only=ON')
    db.row_factory = sqlite3.Row


def baseline(db, method, mode, text, prop):
    if method == 'fts5':
        phrase = '"' + text.replace('"', '""') + '"' + ('*' if mode == 'prefix' else '')
        sql = 'SELECT e.* FROM terms JOIN evidence e ON e.rowid=terms.rowid WHERE terms MATCH ? AND e.property_id=?'
        args = (phrase, prop)
    elif mode == 'exact':
        sql = 'SELECT * FROM evidence WHERE text=? AND property_id=?'
        args = (text, prop)
    else:
        # Fixture prefix ends in ASCII O. A binary interval avoids LIKE folding.
        sql = 'SELECT * FROM evidence WHERE text>=? AND text<? AND property_id=?'
        args = (text, text[:-1] + chr(ord(text[-1]) + 1), prop)
    return [dict(row) for row in db.execute(sql, args)]


def fresh(page):
    if page['status'] != 'ok' or page['stale']:
        raise RuntimeError('discovery response unavailable or stale')
    return page


def pages(db, operation, **kwargs):
    cursor = None
    while True:
        page = fresh(operation(db, cursor=cursor, **kwargs))
        yield from page['items']
        if page['end']:
            return
        cursor = page['next_cursor']


def nyx_rows(db, projector_version, mode, text, prop):
    rows = []
    for hit in pages(db, discovery.find_mention, projector_version=projector_version, mode=mode, text=text):
        for belief in pages(db, discovery.list_beliefs, projector_version=projector_version,
                            subject_id=hit['subject_id'], property_id=prop):
            details = fresh(discovery.read_details(db, projector_version=projector_version, handle=belief['handle']))
            if details['retained']:
                raise RuntimeError('fixture contains no ending transitions')
            for candidate in details['live']:
                event_id, = candidate['supporting_events']
                row = {k: candidate[k] for k in ('mention_id', 'subject_id', 'belief_id', 'property_id',
                                                  'claim_candidate_id', 'value')}
                rows.append(dict(row, text=hit['text'], event_id=event_id))
    return rows


def lines(rows):
    """Stable evidence order for packing only. Include the final LF in bytes."""
    return tuple((json.dumps(row, ensure_ascii=False, sort_keys=True, separators=(',', ':'))
                  + '\n').encode('utf-8') for row in sorted(rows, key=lambda r: r['claim_candidate_id']))


def pack(records, budget):
    size = 0
    for i, row in enumerate(records):
        size += len(row)
        if size > budget:
            return records[:i]
    return records


def score(actual, expected):
    # Compare whole evidence rows. A wrong value under the right ID is a miss.
    correct = len(set(actual) & set(expected))
    return dict(correct=correct, returned=len(actual), expected=len(expected),
                complete=correct == len(actual) == len(expected),
                utf8_bytes=sum(map(len, actual)),
                sha256=hashlib.sha256(b"".join(actual)).hexdigest(),
                candidate_ids=[json.loads(line)['claim_candidate_id'] for line in actual])


def measure(db, lookup, repeat, budget):
    def read():
        db.execute('BEGIN')
        try:
            full = lines(lookup())
            return full, pack(full, budget)
        finally:
            db.execute('ROLLBACK')

    expected = read()  # warm statement and page caches
    times = []
    for _ in range(repeat):
        start = perf_counter_ns()
        result = read()
        times.append(perf_counter_ns() - start)
        if result != expected:
            raise RuntimeError('unstable retrieval')
    steps = 0

    def tick():
        nonlocal steps
        steps += 1
        return 0

    db.set_progress_handler(tick, 1)
    try:
        if read() != expected:
            raise RuntimeError('instrumentation changed retrieval')
    finally:
        db.set_progress_handler(None, 0)
    return expected[0], expected[1], dict(samples_ns=times, median_ns=median(times), vm_callbacks=steps)


def summarize(cases, method):
    readings = [case['methods'][method] for case in cases]
    result = dict(median_ns=median(t for r in readings for t in r['samples_ns']),
                  vm_callbacks=sum(r['vm_callbacks'] for r in readings))
    for phase in ('all_rows', 'context'):
        scores = [r[phase] for r in readings]
        totals = {key: sum(s[key] for s in scores)
                  for key in ('complete', 'correct', 'returned', 'expected', 'utf8_bytes')}
        totals['precision'] = totals['correct'] / totals['returned'] if totals['returned'] else None
        totals['recall'] = totals['correct'] / totals['expected']
        totals['failed_tasks'] = [c['task'] for c, s in zip(cases, scores) if not s['complete']]
        result[phase] = totals
    return result


def fingerprint(path, reader, db):
    for conn in reader, db:
        if conn.in_transaction or conn.execute('PRAGMA query_only').fetchone()[0] != 1:
            raise RuntimeError('read boundary violated')
    wal = Path(str(path) + '-wal')
    if wal.exists() and wal.stat().st_size:
        raise RuntimeError('unexpected WAL contents')
    return (hashlib.sha256(path.read_bytes()).digest(), hashlib.sha256(db.serialize()).digest(),
            reader.total_changes, db.total_changes)


def run(*, projector_version, distractors=8, repeat=3, budget=512):
    if projector_version != '3' or distractors < 0 or repeat < 1 or budget < 1:
        raise ValueError('requires projector 3, nonnegative distractors, positive repeat and budget')
    rows = list(fixture(distractors))
    cases = []
    with tempfile.TemporaryDirectory(prefix='nyx-retrieval-') as directory:
        path = Path(directory) / 'fresh.sqlite'
        populate(path, rows, projector_version)
        with closing(storage.open_readonly(path)) as reader, closing(sqlite3.connect(':memory:')) as db:
            controls(db, rows)
            before = fingerprint(path, reader, db)
            for name, mode, text, prop, subjects in TASKS:
                wanted = {f's{n:04}' for n in subjects}
                expected = lines(row for row in rows if row['subject_id'] in wanted and row['property_id'] == prop)
                case = dict(task=name, mode=mode, cue=text, property_id=prop,
                            expected=[json.loads(line) for line in expected], methods={})
                cases.append(case)
                for method in ('literal', 'fts5', 'nyx'):
                    if method == 'nyx':
                        conn, lookup = reader, partial(nyx_rows, reader, projector_version, mode, text, prop)
                    else:
                        conn, lookup = db, partial(baseline, db, method, mode, text, prop)
                    full, limited, cost = measure(conn, lookup, repeat, budget)
                    case['methods'][method] = dict(all_rows=score(full, expected), context=score(limited, expected),
                                                   **cost)
            if before != fingerprint(path, reader, db):
                raise RuntimeError('read changed a database')
    return dict(format='nyx-synthetic-retrieval/1', projector_version=projector_version,
                python=platform.python_version(), sqlite=sqlite3.sqlite_version,
                distractors=distractors, candidates=len(rows), repeat=repeat, budget_bytes=budget,
                read_only_checked=True, events=len(rows) + len({r['mention_id'] for r in rows}),
                summary={m: summarize(cases, m) for m in ('literal', 'fts5', 'nyx')},
                notes=[
                    'Cue intent is a fixture target. Interior token and case variant exceed the literal contract.',
                    'Context packs whole JSONL rows by candidate ID. Order confers no authority.',
                    'Precision and recall pool full-row matches across tasks. Complete includes the empty task.',
                    'Warm read timings include transaction, retrieval and rendering. No callback during timing.',
                    'SQLite progress callbacks at interval 1 on one extra read approximate VM work only.',
                    'Prejoined in-memory controls lack publication, provenance and Merkle checks.',
                    'Tiny deterministic sample. No inference about quality, token costs or production latency.',
                ], cases=cases)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--projector-version', choices=['3'], required=True)
    parser.add_argument('--distractors', type=int, default=8)
    parser.add_argument('--repeat', type=int, default=3)
    parser.add_argument('--budget', type=int, default=512)
    sys.stdout.buffer.write((json.dumps(run(**vars(parser.parse_args())), ensure_ascii=False, indent=2) + "\n").encode("utf-8"))


if __name__ == '__main__':
    main()
