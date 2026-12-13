"""Separate one audited opening from first and repeated bounded client recall."""
import argparse
from contextlib import closing
import hashlib
from pathlib import Path
import sqlite3
from statistics import median
import sys
from tempfile import TemporaryDirectory
from time import perf_counter_ns, process_time_ns
import tracemalloc
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / 'src')]
from scripts import agent_memory as memory, probe_agent_memory as fixture, probe_candidate_reads as work

LIMITS = dict(max_items=8, max_bytes=8192)


def inputs(shape, count):
    # Match the number of mention and observation events in both histories.
    for i in range(count):
        wide = shape == 'wide'
        key = f'pier-{i:04}'
        yield 'mention', key, key, fixture.CUE if wide or not i else f'Elsewhere {i}'
        yield 'observe', key if wide else 'pier-0000', f'claim-{i:04}', f'{i} m'


def measure(call, repeat):
    wall, cpu = [], []
    for _ in range(repeat):
        start, ticks = perf_counter_ns(), process_time_ns()
        call()
        cpu.append((process_time_ns() - ticks) / 1e6)
        wall.append((perf_counter_ns() - start) / 1e6)
    tracemalloc.start()
    try:
        call()
        peak = tracemalloc.get_traced_memory()[1]
    finally:
        tracemalloc.stop()
    return dict(wall_ms=median(wall), cpu_ms=median(cpu), python_peak_bytes=peak)


def sample(version, shape, count, repeat):
    if (version not in ('3', '4') or shape not in ('wide', 'dense')
            or not 1 <= count <= 128 or not 1 <= repeat <= 20):
        raise ValueError('expected explicit shape, projector, 1..128 claims and 1..20 repetitions')
    with TemporaryDirectory(prefix='nyx-recall-') as tmp, closing(sqlite3.connect(':memory:')) as db:
        home = Path(tmp) / 'trial'
        owner = memory.identity('survey-bot', version)
        memory.administer(home, owner, 'init')
        clock = [None]
        with closing(memory.Service(home, owner, 'survey', writable=True)) as service, patch.object(
                memory.writer, 'clock_now', lambda: clock[0]), patch.object(
                fixture, 'inputs', lambda *_: inputs(shape, count)):
            rows, events = fixture.populate(service, count, False, False, clock)
        path = home / memory.DB
        with closing(sqlite3.connect(path)) as conn:
            if conn.execute('PRAGMA wal_checkpoint(TRUNCATE)').fetchone() != (0, 0, 0):
                raise RuntimeError('checkpoint busy')
        original = memory.checksum(path)
        result = compare(path, owner, shape, count, repeat, rows, db)
        if memory.checksum(path) != original or events != 2 * count:
            raise RuntimeError('unexpected store change or length')
        return dict(projector_version=version, shape=shape, claims=count, events=events,
                    db_bytes=path.stat().st_size, repetitions=repeat, python=sys.version.split()[0],
                    sqlite_version=sqlite3.sqlite_version, **result)


def compare(path, owner, shape, count, repeat, rows, db):
    # The input rows and write receipts supply the expected ordering and exact bytes.
    ordered = sorted(rows, key=lambda r: (r['mention_id'], r['candidate_id']))
    lines = [memory.encode(row) + '\n' for row in ordered]
    complete = ''.join(lines)
    expected = ''.join(lines[:8])
    beliefs = count if shape == 'wide' else 1
    if len(lines) != count or len(expected.encode()) > LIMITS['max_bytes']:
        raise RuntimeError('invalid workload')
    query = dict(fixture.QUERY, **LIMITS)

    def audit():
        with memory.checked(path, owner) as (_, report, sources):
            if not report['ok'] or len(sources) != count * 2:
                raise RuntimeError('audit failed')

    costs = dict(audit=measure(audit, repeat))
    with memory.checked(path, owner) as (reader, report, sources):
        def view():
            return memory.View(reader, report, sources, owner['projector_version'])

        def verify(answer, full=False):
            shown = count if full else min(8, count)
            target = complete if full else expected
            if (answer['context'] != target or answer['utf8_bytes'] != len(target.encode())
                    or answer['returned'] != shown or answer['omitted'] != count - shown
                    or answer['complete'] != (shown == count) or answer['truncated'] != (shown < count)
                    or answer['mentions'] != beliefs or answer['beliefs'] != beliefs
                    or answer['live'] != count or answer['retained']):
                raise RuntimeError('evidence changed')

        def first():
            verify(view().recall(**query))

        first()
        costs['first'] = measure(first, repeat)
        _, costs['first_sql'] = work.traced(reader, first)
        warm = view()
        verify(warm.recall(**query))

        def again():
            verify(warm.recall(**query))

        costs['warmed'] = measure(again, repeat)
        _, costs['repeat_sql'] = work.traced(reader, again)
        verify(view().recall(**fixture.QUERY), full=True)
        if (not reader.in_transaction or reader.total_changes or warm.position != 2 * count
                or warm.stale or costs['first_sql']['relations'] != count):
            raise RuntimeError('transaction, coverage or prefix changed')

    # Prebuilt, unverified live-only lookups. Include ordering and the same packing.
    index = {(fixture.CUE, fixture.PROP): rows}
    db.execute('CREATE TABLE evidence(text,property,document)')
    db.execute('CREATE INDEX literal ON evidence(text,property)')
    db.executemany('INSERT INTO evidence VALUES(?,?,?)',
                   [(r['text'], r['property_id'], memory.encode(r)) for r in rows])
    db.commit()
    db.execute('PRAGMA query_only=ON')
    key = fixture.CUE, fixture.PROP

    def check(found):
        result = memory.pack(sorted(found, key=lambda r: (r['mention_id'], r['candidate_id'])), **LIMITS)
        if result['context'] != expected or result['omitted'] != max(0, count - 8):
            raise RuntimeError('control changed')

    def sql():
        check(memory.parse(doc) for doc, in db.execute(
            'SELECT document FROM evidence WHERE text=? AND property=?', key))

    return dict(beliefs=beliefs, returned=min(count, 8), omitted=max(0, count - 8),
                complete_sha256=hashlib.sha256(complete.encode()).hexdigest(),
                context_bytes=len(expected.encode()), dictionary=measure(lambda: check(index[key]), repeat),
                sqlite=measure(sql, repeat), **costs)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--projector-version', required=True, choices=('3', '4'))
    parser.add_argument('--sizes', type=int, nargs='+', required=True)
    parser.add_argument('--repeat', type=int, required=True)
    args = parser.parse_args()
    for size in args.sizes:
        for kind in ('wide', 'dense'):
            print(memory.encode(sample(args.projector_version, kind, size, args.repeat)), flush=True)
