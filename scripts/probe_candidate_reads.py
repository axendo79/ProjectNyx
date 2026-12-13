"""Reproduce detail-read cost on an isolated replacement chain. No existing DB input."""
import argparse
from contextlib import closing
import hashlib
import json
from pathlib import Path
import sqlite3
from statistics import median
import sys
from tempfile import TemporaryDirectory
from time import perf_counter_ns, process_time_ns
import tracemalloc

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / 'src')]
from nyx import discovery, discovery_index, hashing, storage, writer
from scripts import probe_deep_history, verify_store


def seed(db, projector_version, count, clock):
    discovery_index.reconcile(db, as_of=probe_deep_history.START.isoformat())
    for env, body in probe_deep_history.history('transitions', count):
        clock[0] = env.recorded_at
        if projector_version == '3':
            storage.safe_append_event(db, env, body, '3')
        elif projector_version == '4':
            pair = writer.prepare_strict_event(event_id=env.event_id, event_type=env.event_type,
                origin_type=env.origin_type, source=json.loads(env.source), source_class=env.source_class,
                occurred_at=env.occurred_at, payload=' ' + body.ciphertext,
                entity_refs=json.loads(env.entity_refs), projector_version='4')
            storage.append_submission(db, pair, '4')
        else:
            raise ValueError('choose projector 3 or 4')
        if storage.materialize_pending(db, env.recorded_at, projector_version) != 1:
            raise RuntimeError('incomplete publication')


def traced(db, read):
    statements = []
    db.set_trace_callback(statements.append)
    try:
        result = read()
    finally:
        db.set_trace_callback(None)
    nodes = [sql for sql in statements if 'FROM committed_nodes WHERE' in sql]
    return result, dict(statements=len(statements), node_reads=len(nodes), distinct_nodes=len(set(nodes)),
        roots=sum('FROM committed_roots WHERE' in sql for sql in statements),
        relations=sum('FROM candidate_relations WHERE' in sql for sql in statements))


def measure(db, read, repeat):
    expected, metrics = traced(db, read)
    wall, cpu = [], []
    for _ in range(repeat):
        start, ticks = perf_counter_ns(), process_time_ns()
        actual = read()
        cpu.append((process_time_ns() - ticks) / 1e6)
        wall.append((perf_counter_ns() - start) / 1e6)
        if db.in_transaction or db.total_changes or actual != expected:
            raise RuntimeError('inconsistent read')
    tracemalloc.start()
    try:
        read()
        peak = tracemalloc.get_traced_memory()[1]
    finally:
        tracemalloc.stop()
    digest = hashlib.sha256(hashing.canonical_json(expected).encode()).hexdigest()
    return expected, dict(**metrics, wall_ms=median(wall), cpu_ms=median(cpu),
                          python_peak_bytes=peak, result_sha256=digest)


def sample(path, *, projector_version, count, repeat):
    if not 3 <= count <= 1000 or not 1 <= repeat <= 20:
        raise ValueError('expected 3..1000 events and 1..20 repetitions')
    clock = [None]
    with closing(storage.init_db(path, create=True, indexed_projectors={projector_version},
                                 clock=lambda: clock[0])) as db:
        seed(db, projector_version, count, clock)
    report = verify_store.verify_discovery(path, projector_version=projector_version)
    if not report['ok'] or report['pending'] or report['event_count'] != count:
        raise RuntimeError('audit failed')
    with closing(storage.open_readonly(path)) as reader:
        handle, = discovery.list_beliefs(reader, subject_id='s-000000',
                                         projector_version=projector_version)['items']
        sets, work = measure(reader, lambda: storage.read_candidate_sets(
            reader, 'b-000000', projector_version), repeat)
        detail, costs = measure(reader, lambda: discovery.read_details(
            reader, projector_version=projector_version, handle=handle['handle']), repeat)
        if (detail['stale'] or any(detail[k] != v for k, v in sets.items())
                or len(sets['live']) != 1 or len(sets['retained']) != count - 2
                or work['relations'] != count - 1 or costs['relations'] != count - 1):
            raise RuntimeError('candidate coverage changed')
    return dict(projector_version=projector_version, events=count, repeat=repeat, sets=work, detail=costs,
                python=sys.version.split()[0], sqlite=sqlite3.sqlite_version)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--projector-version', choices=['3', '4'], required=True)
    parser.add_argument('--sizes', nargs='+', type=int, default=[16, 64, 128])
    parser.add_argument('--repeat', type=int, default=5)
    args = parser.parse_args()
    for n in args.sizes:
        with TemporaryDirectory(prefix='nyx-read-work-') as tmp:
            print(json.dumps(sample(Path(tmp) / 'sample', projector_version=args.projector_version,
                                    count=n, repeat=args.repeat)), flush=True)
