"""Paired synthetic reads over real loopback. Compare one worker with two isolated homes."""
import argparse
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing, contextmanager, ExitStack
from hashlib import sha256
import multiprocessing
from pathlib import Path
import sqlite3
import sys
from tempfile import TemporaryDirectory
from time import perf_counter_ns, process_time_ns
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / 'src')]
from nyx import writer
from scripts import agent_memory as memory, local_memory as local, local_transport as wire
from scripts import probe_agent_memory as fixture


def require(condition):
    if not condition:
        raise RuntimeError('inconsistent contention trial')


def peak():
    if sys.platform == 'linux':
        try:
            for line in Path('/proc/self/status').read_text().splitlines():
                if line.startswith('VmHWM:') and line.endswith('kB'):
                    return int(line.split()[1])
        except OSError:
            pass
    return None


def serve(home, sender):
    """A fresh worker measures dispatch only. The client also measures the complete call."""
    class Observed:
        def dispatch(self, token, data):
            start = perf_counter_ns()
            sender.send(start)
            cpu = process_time_ns()
            answer = app.dispatch(token, data)
            used = process_time_ns() - cpu
            sender.send((perf_counter_ns(), used, peak()))
            return answer

    with sender, local.exclusive(home) as config, local.Supervisor(home, config).serving() as app:
        with wire.Loopback(Observed()) as listener:
            sender.send(listener.server_address[1])
            while not app.stopping:
                listener.handle_request()


def receive(channel):
    if not channel.poll(45):
        raise TimeoutError('no worker response')
    return channel.recv()


@contextmanager
def worker(home):
    context = multiprocessing.get_context('spawn')
    channel, sender = context.Pipe(duplex=False)
    process = context.Process(target=serve, args=(home, sender))
    process.start()
    sender.close()
    try:
        endpoint = (receive(channel), channel)
        yield endpoint
        result = wire.call(endpoint[0], local.keyfile(home / 'keys/operator.key'), b'{"op":"stop"}')
        require(result.get('service') == 'stopping')
        process.join(timeout=10)
        require(process.exitcode == 0)
    finally:
        if process.is_alive():
            process.terminate()
            process.join(timeout=10)
        channel.close()
        process.close()


def seed(home, name, projector_version, count):
    root = local.store(home, name)
    owner = memory.identity(name, projector_version)
    clock = [None]
    with closing(memory.Service(root, owner, 'survey', writable=True)) as client, patch.object(
            writer, 'clock_now', lambda: clock[0]):
        rows, events = fixture.populate(client, count, False, False, clock)
    expected = sorted((r for r in rows if r['text'] == fixture.CUE and r['ending'] is None),
                      key=lambda r: (r['mention_id'], r['candidate_id']))
    require({r['candidate_id']: fixture.signature(r) for r in expected} == fixture.LIVE)
    db = root / memory.DB
    with closing(sqlite3.connect(db)) as conn:
        require(conn.execute('PRAGMA wal_checkpoint(TRUNCATE)').fetchone() == (0, 0, 0))
    return dict(db=db, owner=owner, events=events, expected=expected, digest=memory.checksum(db),
                db_bytes=db.stat().st_size)


def client(port, home, store, op):
    name = store['owner']['agent']
    if op == 'status':
        token = local.keyfile(home / 'keys/operator.key')
        raw = b'{"op":"status"}'
    else:
        token = local.keyfile(home / f'keys/read-{name}.key')
        query = dict(fixture.QUERY, op=op, max_bytes=2048, max_items=8)
        raw = memory.encode(dict(agent=name, session='read', request=query)).encode()
    start = perf_counter_ns()
    answer = wire.call(port, token, raw)
    finish = perf_counter_ns()
    require(answer['status'] == 'ok')
    if op == 'status':
        require(answer['service'] == 'running')
    else:
        require(answer['complete'] and not answer['stale'] and answer['agent'] == name
                and answer['tip'] == store['events'] and answer['projector_version'] ==
                store['owner']['projector_version'] and fixture.unpack(answer) == store['expected'])
    return start, finish, sha256(memory.encode(answer).encode()).hexdigest()


def metrics(result, endpoint, entered=None):
    start, finish, digest = result
    if entered is None:
        entered = receive(endpoint[1])
    exited, cpu, kib = receive(endpoint[1])
    require(start <= entered <= exited <= finish)
    return dict(wall_ms=(finish-start)/1e6, before_dispatch_ms=(entered-start)/1e6,
                dispatch_ms=(exited-entered)/1e6, cpu_ms=cpu/1e6, peak_kib=kib,
                answer_sha256=digest), entered, exited


def sample(root, *, projector_version, count, repeat, separate):
    if not 0 <= count <= 250 or not 1 <= repeat <= 10:
        raise ValueError('expected 0..250 distractors and 1..10 repetitions')
    large = root / 'primary'
    small = root / 'peer' if separate else large
    homes = {'large': large, 'small': small}
    for home in dict.fromkeys(homes.values()):
        local.initialize(home, {k: projector_version for k, v in homes.items() if v == home}, 'compact')
    a = seed(large, 'large', projector_version, count)
    b = seed(small, 'small', projector_version, 0)
    pairs = []
    with ExitStack() as stack:
        first = stack.enter_context(worker(large))
        second = stack.enter_context(worker(small)) if separate else first
        pool = stack.enter_context(ThreadPoolExecutor(max_workers=1))
        primary = (first[0], large, a, 'recall')
        stable = metrics(client(*primary), first)[0]['answer_sha256']
        for op in ('status', 'recall'):
            peer = (second[0], small, b, op)
            expected = metrics(client(*peer), second)[0]['answer_sha256']
            for _ in range(repeat):
                alone, _, _ = metrics(client(*peer), second)
                pending = pool.submit(client, *primary)
                started = receive(first[1])
                follower = client(*peer)
                slow, _, end = metrics(pending.result(), first, started)
                paired, entered, _ = metrics(follower, second)
                require(slow['answer_sha256'] == stable)
                require(paired['answer_sha256'] == expected == alone['answer_sha256'])
                require(started <= follower[0] and (separate or entered >= end))
                pairs.append(dict(op=op, sent_during=follower[0] < end,
                                  entered_during=entered < end, finished_during=follower[1] < end,
                                  alone=alone, leader=slow, follower=paired))
    for store in (a, b):
        path = store['db']
        require(memory.checksum(path) == store['digest'] and not Path(str(path) + '-wal').exists())
        with memory.checked(path, store['owner']) as (_, report, sources):
            require(report['ok'] and len(sources) == store['events'])
    return dict(projector_version=projector_version, separate=separate, large_events=a['events'],
                small_events=b['events'], large_bytes=a['db_bytes'], small_bytes=b['db_bytes'],
                python=sys.version.split()[0], sqlite=sqlite3.sqlite_version, pairs=pairs)


def compare(*, projector_version, count, repeat):
    results = []
    for separate in (False, True):
        with TemporaryDirectory(prefix='nyx-pair-') as folder:
            results.append(sample(Path(folder), projector_version=projector_version,
                                  count=count, repeat=repeat, separate=separate))
    for shared, isolated in zip(results[0]['pairs'], results[1]['pairs'], strict=True):
        for key in ('alone', 'leader', 'follower'):
            require(shared[key]['answer_sha256'] == isolated[key]['answer_sha256'])
    return results


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--projector-version', choices=['3', '4'], required=True)
    parser.add_argument('--distractors', type=int, nargs='+', default=[0, 27, 59])
    parser.add_argument('--repeat', type=int, default=5)
    args = parser.parse_args()
    for count in args.distractors:
        for row in compare(projector_version=args.projector_version, count=count, repeat=args.repeat):
            print(memory.encode(row), flush=True)
