"""Offline persistent stdio measurements. Only generated homes and fixed schedules."""
import argparse
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing, contextmanager, ExitStack
from hashlib import sha256
import json
from pathlib import Path
import sqlite3
import subprocess
import sys
from tempfile import TemporaryDirectory
from threading import Barrier, Timer
from time import perf_counter_ns
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / 'src')]
from nyx import writer
from scripts import agent_memory, local_memory, probe_agent_memory as fixtures


EVENTS = (10, 30, 64)
CYCLES = (1, 4, 8)
ROUND = ('live', 'history', 'miss', 'batch')
# At the next request boundary the previous reply has been flushed. Record
# counters on a separate pipe, without forcing GC or modifying the service.
WORKER = """
import gc, json, sys, time, tracemalloc
from types import SimpleNamespace
root = sys.argv.pop(1)
traced = sys.argv.pop(1) == '1'
sys.path[:0] = [root, root + '/src']
from scripts import local_memory
source = sys.stdin

class Observe:
    def readline(self, *args):
        cpu = time.process_time_ns()
        live, peak = tracemalloc.get_traced_memory() if traced else (None, None)
        sample = dict(cpu_ns=cpu, live_bytes=live, peak_bytes=peak,
                      collections=sum(s['collections'] for s in gc.get_stats()),
                      rss_bytes=None, high_water_bytes=None)
        if sys.platform == 'linux':
            try:
                with open('/proc/self/status', encoding='ascii', errors='replace') as status:
                    for line in status:
                        if line.startswith(('VmRSS:', 'VmHWM:')):
                            key = 'rss_bytes' if line.startswith('VmRSS:') else 'high_water_bytes'
                            sample[key] = int(line.split()[1]) * 1024
            except OSError:
                pass
        print(json.dumps(sample), file=sys.stderr, flush=True)
        if traced:
            tracemalloc.reset_peak()
        return source.buffer.readline(*args)

sys.stdin = SimpleNamespace(buffer=Observe())
if traced:
    tracemalloc.start()
sys.exit(local_memory.main())
"""


def require(condition):
    if not condition:
        raise RuntimeError('synthetic observation failed verification')


def validate_sample(sample, traced, prior_cpu):
    require(type(sample) is dict and set(sample) == {
        'cpu_ns', 'collections', 'live_bytes', 'peak_bytes', 'rss_bytes', 'high_water_bytes'})
    for name, value in sample.items():
        if name in ('rss_bytes', 'high_water_bytes') and value is None:
            continue
        if name in ('live_bytes', 'peak_bytes') and not traced:
            require(value is None)
            continue
        require(type(value) is int and value >= 0)
    require(sample['cpu_ns'] >= prior_cpu)
    if traced:
        require(sample['peak_bytes'] >= sample['live_bytes'])


def seed(root, version, events):
    name = 'east' if version == '3' else 'west'
    home = root / name
    local_memory.initialize(home, {name: version}, 'compact')
    folder = local_memory.store(home, name)
    db = folder / agent_memory.DB
    stamp, receipts = [None], []
    owner = agent_memory.identity(name, version)
    with closing(agent_memory.Service(folder, owner, 'survey', writable=True)) as service, \
            patch.object(writer, 'clock_now', lambda: stamp[0]):
        submit = service.submit

        def record(request):
            reply = submit(request)
            require(reply['retry'] is False and reply['committed']['event_id'] == request['event_id'])
            receipts.append(reply['committed'])
            return reply

        with patch.object(service, 'submit', record):
            rows, count = fixtures.populate(service, (events - 10) // 2, False, version == '3', stamp)
        require(count == len(receipts) == events)
    with closing(sqlite3.connect(db)) as conn:
        require(conn.execute('PRAGMA wal_checkpoint(TRUNCATE)').fetchone() == (0, 0, 0))
    return dict(home=home, name=name, version=version, db=db, digest=sha256(db.read_bytes()).digest(),
                records={r['candidate_id']: r for r in rows}, receipts=receipts)


@contextmanager
def launch(case, traced):
    home = case['home']
    key = home / 'keys' / ('read-' + case['name'] + '.key')
    args = [sys.executable, '-IBS', '-c', WORKER, str(ROOT), str(int(traced)),
            'stdio', '--home', str(home), '--key-file', str(key)]
    proc = subprocess.Popen(args, cwd=home, stdin=subprocess.PIPE,
                            stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    timer = Timer(240, proc.kill)
    timer.start()
    try:
        ready = agent_memory.parse(proc.stderr.readline(4096).decode())
        yield proc, ready
        proc.stdin.close()
        # Every schedule contains one deliberate denial.
        require(proc.wait(timeout=15) == 1)
        require(not proc.stdout.read(1) and not proc.stderr.read(1))
    finally:
        timer.cancel()
        if proc.poll() is None:
            proc.kill()
        proc.wait()
        proc.stdin.close()
        proc.stdout.close()
        proc.stderr.close()
    require(sha256(case['db'].read_bytes()).digest() == case['digest'])


def request(case, task):
    query = dict(text='Harbor', mode='exact', property_id='depth', scope='live',
                 max_items=8, max_bytes=2048)
    item = dict(query, op='recall')
    name = case['name']
    if task == 'history':
        item.update(as_of=case['receipts'][3]['recorded_at'], scope='history')
    elif task == 'miss':
        item.update(text='Nowhere')
    elif task == 'batch':
        item = dict(op='batch', queries=[query, dict(query, scope='history', max_bytes=4096),
                                         dict(query, text='Nowhere')])
    elif task == 'denied':
        name = 'west' if name == 'east' else 'east'
    return agent_memory.encode(dict(agent=name, session='read', request=item)).encode() + b'\n'


def check(case, task, raw):
    reply = agent_memory.parse(raw.decode())
    if task == 'denied':
        require(agent_memory.encode(reply) == agent_memory.encode(dict(status='denied', complete=False)))
        return 0
    count = len(case['receipts'])
    historical = task == 'history'
    pos = 4 if historical else count
    anchor = case['receipts'][pos - 1]
    unchecked = [dict(check='coverage', location='projected_as_of',
                      message='evaluation-only time is not compared; no shared evaluation time was requested')]
    envelope = dict(status='ok', format='nyx-agent-fixture/1', complete=True, stale=False,
                    agent=case['name'], session='read', projector_version=case['version'],
                    tip=count, published=count, position=pos, prefix_hash=anchor['event_hash'],
                    as_of=anchor['recorded_at'] if historical else None, unchecked=unchecked,
                    source='replay' if historical else 'published')
    live = ['fix', 'old', 'alt'] if case['version'] == '3' else ['alt', 'fix', 'old']
    retained = ['bad', 'fix', 'old', 'temp', 'alt'] if case['version'] == '3' else ['alt', 'bad', 'fix', 'old', 'temp']
    want = dict(live=[live], history=[['bad', 'old', 'temp']], miss=[[]], batch=[live, retained, []])
    expected = []
    for index, ids in enumerate(want[task]):
        rows = [case['records'][key] for key in ids]
        if historical:
            rows = [dict(row, ending=None, live_status='live') for row in rows]
        context = ''.join(agent_memory.encode(row) + '\n' for row in rows)
        subjects = 1 if historical else (2 if ids else 0)
        expected.append(dict(context=context, utf8_bytes=len(context.encode()), complete=True,
                             returned=len(ids), truncated=False, omitted=0,
                             scope='history' if historical or index == 1 else 'live', order='index',
                             mentions=subjects, beliefs=subjects, live=3 if ids else 0,
                             retained=2 if ids and not historical else 0))
    if task == 'batch':
        envelope['items'] = expected
    else:
        envelope.update(expected[0])
    # Compare the entire disclosure, including numeric types and exact evidence lines.
    require(agent_memory.encode(reply) == agent_memory.encode(envelope))
    return sum(item['utf8_bytes'] for item in expected)


def read(proc, payload, barrier):
    if barrier is not None:
        barrier.wait(timeout=15)
    start = perf_counter_ns()
    proc.stdin.write(payload)
    proc.stdin.flush()
    raw = proc.stdout.readline(1 << 20)
    end = perf_counter_ns()
    require(raw.endswith(b'\n'))
    return start, end, raw, agent_memory.parse(proc.stderr.readline(4096).decode())


def run(cases, schedule, paired, traced, digests):
    workers, prior = {}, {}
    overlap = 0
    with ExitStack() as stack:
        children = {}
        for version, case in cases.items():
            child, ready = stack.enter_context(launch(case, traced))
            validate_sample(ready, traced, 0)
            children[version] = child
            prior[version] = ready['cpu_ns']
            workers[version] = [dict(ready, task='ready', elapsed_ns=0, output_bytes=0, context_bytes=0)]
        pool = stack.enter_context(ThreadPoolExecutor(max_workers=2))
        for i, task in enumerate(schedule):
            barrier = Barrier(2) if paired else None
            args = [(children[v], request(case, task), barrier) for v, case in cases.items()]
            if paired:
                calls = [pool.submit(read, *arg) for arg in args]
                replies = [call.result(timeout=60) for call in calls]
            else:
                replies = [read(*arg) for arg in args]
            if i < len(schedule) - 2:
                overlap += int(max(r[0] for r in replies) < min(r[1] for r in replies))
            for version, (start, end, raw, metrics) in zip(cases, replies, strict=True):
                context = check(cases[version], task, raw)
                digest = sha256(raw).digest()
                require(digests.setdefault((version, task), digest) == digest)
                validate_sample(metrics, traced, prior[version])
                cpu = metrics['cpu_ns']
                metrics.update(task=task, cpu_ns=cpu - prior[version], elapsed_ns=end - start,
                               context_bytes=context, output_bytes=len(raw))
                workers[version].append(metrics)
                prior[version] = cpu
    return dict(paired=paired, traced=traced, workers=workers, overlap=overlap)


def measure(events, cycles):
    if type(events) is not int or events not in EVENTS or type(cycles) is not int or cycles not in CYCLES:
        raise ValueError('unsupported synthetic schedule')
    with TemporaryDirectory() as directory:
        cases = {v: seed(Path(directory), v, events) for v in ('3', '4')}
        schedule = ROUND * cycles + ('denied', 'live')
        digests = {}
        runs = [run(cases, schedule, paired, traced, digests)
                for traced in (False, True) for paired in (False, True)]
        fingerprints = {v: sha256(b''.join(digests[v, task] for task in schedule)).hexdigest() for v in cases}
        sizes = {v: c['db'].stat().st_size for v, c in cases.items()}
        return dict(format='nyx-residency/1', events=events, cycles=cycles,
                    verified_replies=len(schedule) * len(cases) * len(runs),
                    database_bytes=sizes, response_sha256=fingerprints, runs=runs)


def main():
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument('--events', type=int, required=True, choices=EVENTS)
    parser.add_argument('--cycles', type=int, required=True, choices=CYCLES)
    args = parser.parse_args()
    print(json.dumps(measure(args.events, args.cycles), sort_keys=True, separators=(',', ':')))


if __name__ == '__main__':
    main()
