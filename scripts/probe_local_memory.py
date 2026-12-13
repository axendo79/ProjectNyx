"""Measure a disposable local service and simpler lookups. No operational input."""
import argparse
from contextlib import closing
import json
from pathlib import Path
import sqlite3
from statistics import median
import subprocess
import sys
from tempfile import TemporaryDirectory
from time import perf_counter_ns, process_time_ns
import tracemalloc
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / 'src')]
from nyx import writer
from scripts import agent_memory as memory, local_demo, local_memory as local
from scripts import local_transport as wire, probe_agent_memory as fixture

QUERY = dict(fixture.QUERY, max_bytes=2048, max_items=8)
QUERIES = [QUERY, dict(QUERY, max_bytes=840, order='preferred', prefer=['old']),
           dict(QUERY, scope='history', max_bytes=4096), dict(QUERY, text='Missing', max_bytes=512)]


def measure(call, repeat, *, inner=1, allocations=True):
    stable = call()
    walls, cpu = [], []
    for _ in range(repeat):
        start, ticks = perf_counter_ns(), process_time_ns()
        for _ in range(inner):
            value = call()
        cpu.append((process_time_ns() - ticks) / inner / 1e6)
        walls.append((perf_counter_ns() - start) / inner / 1e6)
        if memory.encode(value) != memory.encode(stable):
            raise RuntimeError('response changed during timing')
    metrics = dict(wall_ms=median(walls))
    if allocations:
        tracemalloc.start()
        try:
            call()
            metrics.update(cpu_ms=median(cpu), python_peak_bytes=tracemalloc.get_traced_memory()[1])
        finally:
            tracemalloc.stop()
    return stable, metrics


def controls(rows, gold, repeat):
    result = {}
    with closing(sqlite3.connect(':memory:')) as conn:
        for method, lookup in fixture.controls(conn, rows).items():
            def query():
                live = [r for r in lookup() if r['ending'] is None]
                if method == 'chronological':
                    live.sort(key=lambda r: -r['support'][0]['position'])
                else:
                    live.sort(key=lambda r: (r['mention_id'], r['candidate_id']))
                return memory.pack(live, max_bytes=2048, max_items=8)
            answer, costs = measure(query, repeat, inner=250)
            result[method] = dict(**costs, **grade(answer, gold))
        size = len(conn.serialize())
    return result, size


def grade(answer, gold):
    returned = [memory.encode(row) for row in fixture.unpack(answer)]
    return dict(correct=len(gold.intersection(returned)), returned=len(returned),
                exact=sorted(returned) == sorted(gold), context_bytes=answer['utf8_bytes'])


def check_mixed(rows, replies):
    """Check the decoded evidence independently of batch-vs-single equality."""
    history = sorted((r for r in rows if r['text'] == fixture.CUE),
                     key=lambda r: (r['mention_id'], r['candidate_id']))
    live = [r for r in history if r['ending'] is None]
    preferred = sorted(live, key=lambda r: r['candidate_id'] != 'old')
    expected = [live, preferred[:2], history, []]
    for reply, target in zip(replies, expected, strict=True):
        if memory.encode(fixture.unpack(reply)) != memory.encode(target):
            raise RuntimeError('mixed task evidence differs from input rows')


def sample(home, projector_version, count, repeat):
    if not 0 <= count <= 250 or not 1 <= repeat <= 20:
        raise ValueError('expected 0..250 distractors and 1..20 repetitions')
    config = local.initialize(home, {'survey-bot': projector_version}, 'compact')
    root = local.store(home, 'survey-bot')
    owner = memory.identity('survey-bot', projector_version)
    clock = [None]
    with closing(memory.Service(root, owner, 'survey', writable=True)) as service, patch.object(
            writer, 'clock_now', lambda: clock[0]):
        rows, count_events = fixture.populate(service, count, False, False, clock)
    db = root / memory.DB
    with closing(sqlite3.connect(db)) as conn:
        if conn.execute('PRAGMA wal_checkpoint(TRUNCATE)').fetchone() != (0, 0, 0):
            raise RuntimeError('checkpoint busy')
    before = memory.checksum(db)
    expected = [r for r in rows if r['text'] == fixture.CUE and r['ending'] is None]
    if {r['candidate_id']: fixture.signature(r) for r in expected} != fixture.LIVE:
        raise RuntimeError('bad labels')
    gold = set(map(memory.encode, expected))
    methods, sql_size = controls(rows, gold, repeat)
    token = local.keyfile(home / 'keys/read-survey-bot.key')

    def frame(request):
        return memory.encode(dict(agent='survey-bot', session='probe', request=request)).encode()

    one = [frame(dict(q, op='recall')) for q in QUERIES]
    group = frame(dict(op='batch', queries=QUERIES))
    with local.exclusive(home), local.Supervisor(home, config).serving() as app:
        def dispatch(raw):
            code, value = wire.response(app.dispatch(token, raw))
            if code != 200:
                raise RuntimeError('read failed')
            return memory.parse(value.decode())
        answer, metrics = measure(lambda: dispatch(one[0]), repeat)
        methods['nyx'] = dict(**metrics, **grade(answer, gold))
        if not answer['complete'] or answer['tip'] != count_events or not methods['nyx']['exact']:
            raise RuntimeError('incorrect verified recall')
        separate, serial = measure(lambda: [dispatch(q) for q in one], repeat)
        batch, grouped = measure(lambda: dispatch(group), repeat)
        top = {k: v for k, v in batch.items() if k not in ('items', 'complete')}
        for item, single in zip(batch['items'], separate, strict=True):
            if memory.encode(dict(**top, **item)) != memory.encode(single):
                raise RuntimeError('batch lost context or disclosure')
        check_mixed(rows, separate)
        if (batch['complete'] or not separate[1]['truncated'] or separate[2]['retained'] != 2
                or separate[3]['returned'] or not separate[3]['complete']):
            raise RuntimeError('incorrect mixed batch')
    rss = None
    if sys.platform == 'linux':
        import resource
        rss = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    with local_demo.running(home) as port:
        over_http, latency = measure(lambda: wire.call(port, token, group), repeat, allocations=False)
        if memory.encode(over_http) != memory.encode(batch):
            raise RuntimeError('wire and direct responses differ')
    if memory.checksum(db) != before or Path(str(db) + '-wal').exists():
        raise RuntimeError('unexpected persistent change')
    return dict(projector_version=projector_version, events=count_events, repeat=repeat,
                db_bytes=db.stat().st_size, controls_sql_bytes=sql_size, worker_peak_kib=rss,
                methods=methods, separate=serial, batch=grouped, http_batch=latency,
                context_bytes=[item['utf8_bytes'] for item in separate],
                python=sys.version.split()[0], sqlite=sqlite3.sqlite_version)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument('--projector-version', choices=['3', '4'], required=True)
    parser.add_argument('--repeat', type=int, default=3)
    parser.add_argument('--distractors', type=int, nargs='+', default=[0, 8, 32])
    parser.add_argument('--worker', action='store_true', help=argparse.SUPPRESS)
    args = parser.parse_args()
    for n in args.distractors:
        if args.worker:
            with TemporaryDirectory(prefix='nyx-cost-') as folder:
                record = sample(Path(folder) / 'lab', args.projector_version, n, args.repeat)
                print(memory.encode(record), flush=True)
        else:
            subprocess.run([sys.executable, '-IB', str(Path(__file__).resolve()),
                            '--projector-version', args.projector_version, '--repeat', str(args.repeat),
                            '--distractors', str(n), '--worker'], check=True)
