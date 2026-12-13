"""Measure profile ceilings on invented stores. No operational paths or network."""
import argparse
from contextlib import closing
from hashlib import sha256
from pathlib import Path
import sqlite3
import subprocess
import sys
from tempfile import TemporaryDirectory
from time import perf_counter_ns, process_time_ns
import tracemalloc
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / 'src')]
from scripts import agent_memory as memory, local_memory as local, local_transport as wire
from scripts import probe_agent_memory as history, probe_local_memory as probe

AGENT = 'survey-bot'


def require(condition, message):
    if not condition:
        raise RuntimeError(message)


def measure(action):
    start, ticks = perf_counter_ns(), process_time_ns()
    answer = action()
    cpu, elapsed = process_time_ns() - ticks, perf_counter_ns() - start
    return answer, dict(cpu_ms=cpu / 1e6, wall_ms=elapsed / 1e6)


def check_answer(answer, owner, size, anchor, query, returned, omitted, counts, *, cutoff=None):
    context = answer['context']
    mentions, beliefs, live, retained = counts
    expected = dict(owner, session='survey', status='ok', source='replay' if cutoff else 'published',
                    as_of=cutoff, position=4 if cutoff else size, prefix_hash=anchor, tip=size,
                    published=size, stale=False, scope=query['scope'], order=query.get('order', 'index'),
                    mentions=mentions, beliefs=beliefs, live=live, retained=retained,
                    returned=returned, omitted=omitted, complete=not omitted, truncated=bool(omitted),
                    utf8_bytes=len(context.encode('utf-8')))
    require(memory.encode({k: answer[k] for k in expected}) == memory.encode(expected)
            and expected['utf8_bytes'] <= query['max_bytes'] and returned <= query['max_items']
            and len(history.unpack(answer)) == returned
            and context == ''.join(memory.encode(r) + '\n' for r in history.unpack(answer))
            and isinstance(answer.get('unchecked'), list) and answer['unchecked'], 'incorrect evidence metadata')


def exercise(home, profile, version, size):
    ceiling = local.PROFILES[profile]['events']
    if type(size) is not int or size < 10 or size > ceiling or size % 2:
        raise ValueError('even history size required from 10 through the selected profile ceiling')
    owner = memory.identity(AGENT, version)
    config = local.initialize(home, {AGENT: version}, profile)
    root = local.store(home, AGENT)
    path = root / memory.DB
    clock, first, anchors = [None], [], []

    # Fast fixture construction uses the underlying client, preserving ordinary
    # per-event publication. Admission and all reads below use the supervisor.
    with closing(memory.Service(root, owner, 'survey', writable=True)) as service:
        submit = service.submit

        def record(fields):
            result = submit(fields)
            if not first:
                first.append((dict(fields, op='submit'), result))
            anchors.append(result['committed']['event_hash'])
            return result

        with patch.object(memory.writer, 'clock_now', lambda: clock[0]), patch.object(service, 'submit', record):
            (rows, total), build = measure(lambda: history.populate(service, (size-10)//2, False, False, clock))
    require(total == size, 'fixture length changed')
    with closing(sqlite3.connect(path)) as conn:
        require(conn.execute('PRAGMA wal_checkpoint(TRUNCATE)').fetchone() == (0, 0, 0), 'busy checkpoint')
    before = memory.checksum(path)
    live = [r for r in rows if r['text'] == history.CUE and r['ending'] is None]
    require({r['candidate_id']: history.signature(r) for r in live} == history.LIVE, 'fixture mismatch')
    controls, sql_bytes = probe.controls(rows, set(map(memory.encode, live)), 3)
    reader, writer = [local.keyfile(home / 'keys' / f'{role}-{AGENT}.key') for role in ('read', 'write')]

    def frame(request):
        return memory.encode(dict(agent=AGENT, session='survey', request=request)).encode()

    batch = frame(dict(op='batch', queries=probe.QUERIES))
    singles = [frame(dict(q, op='recall')) for q in probe.QUERIES]
    cutoff = next(r for r in rows if r['candidate_id'] == 'temp')['support'][0]['recorded_at']
    earlier = frame(dict(probe.QUERY, op='recall', as_of=cutoff))
    with local.exclusive(home), local.Supervisor(home, config).serving() as app:
        def read(raw):
            code, body = wire.response(app.dispatch(reader, raw))
            require(code == 200, 'service read failed')
            return memory.parse(body.decode())

        def checked(action, count):
            with patch.object(memory.verify_store, 'verify_connection',
                              wraps=memory.verify_store.verify_connection) as audit:
                result, costs = measure(action)
                require(audit.call_count == count, 'verification count changed')
            return result, dict(costs, audits=count)

        one, single = checked(lambda: [read(raw) for raw in singles], len(singles))
        many, grouped = checked(lambda: read(batch), 1)
        require(many['tip'] == many['published'] == many['position'] == size and not many['stale']
                and not many['complete'] and one[1]['truncated'], 'incorrect status or prefix')
        common = {k: v for k, v in many.items() if k not in ('items', 'complete')}
        for item, separate in zip(many['items'], one, strict=True):
            require(memory.encode(dict(**common, **item)) == memory.encode(separate), 'batch changed answer')
        probe.check_mixed(rows, one)
        for idx, (returned, omitted) in enumerate(((3, 0), (2, 1), (5, 0), (0, 0))):
            counts = (2, 2, 3, 2) if idx < 3 else (0, 0, 0, 0)
            check_answer(one[idx], owner, size, anchors[-1], probe.QUERIES[idx], returned, omitted, counts)
        old, historical = checked(lambda: read(earlier), 1)
        check_answer(old, owner, size, anchors[3], probe.QUERY, 3, 0, (1, 1, 3, 0), cutoff=cutoff)
        expected = [dict(r, ending=None, live_status='live') for r in rows
                    if r['candidate_id'] in ('old', 'bad', 'temp')]
        expected.sort(key=lambda r: r['candidate_id'])
        require(old['source'] == 'replay' and old['position'] == 4 and old['tip'] == size
                and old['complete'] and memory.encode(history.unpack(old)) == memory.encode(expected),
                'historical evidence changed')

        tracemalloc.start()
        try:
            again = read(batch)
            peak = tracemalloc.get_traced_memory()[1]
        finally:
            tracemalloc.stop()
        require(memory.encode(again) == memory.encode(many), 'repeat read changed')
        original, receipt = first[0]
        if size == ceiling:
            fresh = dict(original, event_id='extra', entity_refs=['extra'],
                         payload=dict(original['payload'], mention_id='extra', subject_id='extra'))
            response = app.dispatch(writer, frame(dict(op='submit_many', entries=[original, fresh])))
            require(response['status'] == 'limit' and 'receipts' not in response, 'cap did not refuse batch')
        (code, body), retry_cost = measure(lambda: wire.response(app.dispatch(writer, frame(original))))
        retry = memory.parse(body.decode())
        # The new receipt uses a bool. An exact retry reads SQLite's INTEGER flag.
        require(receipt['payload']['redacted'] is False, 'unexpected first payload')
        expected = dict(owner, session='survey', status='ok', retry=True,
                        committed=receipt['committed'], payload=dict(receipt['payload'], redacted=0))
        require(code == 200 and memory.encode({k: retry[k] for k in expected}) == memory.encode(expected)
                and retry['publication']['stale'] is False
                and retry['publication']['derived_progress']['log_position'] == size
                and retry['publication']['append_freshness']['log_position'] == size, 'original receipt lost')
    require(memory.checksum(path) == before and not Path(str(path)+'-wal').exists(), 'persistent mutation')
    hwm = None
    if sys.platform == 'linux':
        import resource
        hwm = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    return dict(profile=profile, projector_version=version, events=size, at_capacity=size == ceiling,
                python=sys.version.split()[0], sqlite=sqlite3.sqlite_version, worker_peak_kib=hwm,
                db_bytes=path.stat().st_size, build=build, four_calls=single, batch=grouped, early=historical,
                batch_python_peak_bytes=peak, retry=retry_cost, controls=controls, controls_sql_bytes=sql_bytes,
                context_bytes=[v['utf8_bytes'] for v in one], early_context_bytes=old['utf8_bytes'],
                batch_sha256=sha256(memory.encode(many).encode()).hexdigest())


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument('--profile', choices=local.PROFILES, required=True)
    parser.add_argument('--projector-version', choices=['3', '4'], required=True)
    parser.add_argument('--events', type=int, nargs='+')
    parser.add_argument('--worker', action='store_true', help=argparse.SUPPRESS)
    args = parser.parse_args()
    for size in args.events or [local.PROFILES[args.profile]['events']]:
        if args.worker:
            with TemporaryDirectory(prefix='nyx-capacity-') as tmp:
                print(memory.encode(exercise(Path(tmp) / 'trial', args.profile, args.projector_version, size)),
                      flush=True)
        else:
            subprocess.run([sys.executable, '-IB', str(Path(__file__).resolve()), '--profile', args.profile,
                            '--projector-version', args.projector_version, '--events', str(size), '--worker'],
                           check=True)
