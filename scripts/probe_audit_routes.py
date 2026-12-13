"""Compare full audits with and without reuse of pure key routing within one audit."""
import argparse
from collections import Counter
from contextlib import closing
from hashlib import sha256
import json
from pathlib import Path
import sqlite3
import sys
from tempfile import TemporaryDirectory
from time import perf_counter_ns, process_time_ns
import tracemalloc
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / 'src')]
from nyx import hashing, merkle, storage
from scripts import probe_deep_history as fixture, verify_store as audit


def sample(path, shape, size, repetitions):
    if shape not in fixture.SHAPES or not 3 <= size <= 512 or not 2 <= repetitions <= 12:
        raise ValueError('expected a known shape, 3..512 events and 2..12 repetitions')
    version = '3' if shape == 'transitions' else '2'
    with closing(storage.init_db(path, create=True, indexed_projectors=set())) as db:
        for envelope, payload in fixture.history(shape, size):
            storage.safe_append_event(db, envelope, payload, version)
            if storage.materialize_pending(db, envelope.recorded_at, version) != 1:
                raise RuntimeError('publication incomplete')

    build = audit._full_root

    def uncached(members, **unused):
        return build(members)

    def measure(builder):
        with patch.object(audit, '_full_root', builder):
            wall, cpu = perf_counter_ns(), process_time_ns()
            report = audit.verify_store(path, version)
            costs = dict(cpu_ms=(process_time_ns()-cpu)/1e6, wall_ms=(perf_counter_ns()-wall)/1e6)
        if not report['ok'] or report['pending']:
            raise RuntimeError('audit failed')
        del report['db']
        return hashing.canonical_json(report), costs

    expected, _ = measure(uncached)
    counts = {}
    times = {'direct': [], 'reuse': []}
    builders = dict(direct=uncached, reuse=build)
    route, digest = merkle.route, audit.digest
    for method, builder in builders.items():
        work = Counter()

        def key_route(key):
            work['routes'] += 1
            return route(key)

        def node_hash(value):
            if value.get('format') == 'nyx-map/1':
                work[value['kind']] += 1
            return digest(value)

        with patch.object(merkle, 'route', key_route), patch.object(audit, 'digest', node_hash):
            if measure(builder)[0] != expected:
                raise RuntimeError('audit changed under tracing')
        counts[method] = dict(work)

    for i in range(repetitions):
        for name in (reversed(builders) if i % 2 else builders):
            result, costs = measure(builders[name])
            if result != expected:
                raise RuntimeError('different audit result')
            times[name].append(costs)
    peaks = {}
    for method, builder in builders.items():
        tracemalloc.start()
        try:
            if measure(builder)[0] != expected:
                raise RuntimeError('audit changed during allocation measurement')
            peaks[method] = tracemalloc.get_traced_memory()[1]
        finally:
            tracemalloc.stop()
    if any(counts['direct'][k] != counts['reuse'][k] for k in ('leaf', 'branch')):
        raise RuntimeError('node coverage changed')
    return dict(shape=shape, events=size, projector=version, counts=counts, times=times,
                python_peak_bytes=peaks, report_sha256=sha256(expected.encode()).hexdigest(),
                python=sys.version.split()[0], sqlite=sqlite3.sqlite_version)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--sizes', nargs='+', type=int, default=[16, 32, 64])
    parser.add_argument('--repeat', type=int, default=4)
    args = parser.parse_args()
    for n in args.sizes:
        for workload in fixture.SHAPES:
            with TemporaryDirectory(prefix='nyx-audit-') as folder:
                print(json.dumps(sample(Path(folder) / 'trial', workload, n, args.repeat)), flush=True)
