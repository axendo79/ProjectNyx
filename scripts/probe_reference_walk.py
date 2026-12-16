"""Measure structural reference visits in a complete synthetic audit."""
import argparse
from contextlib import closing
from hashlib import sha256
import json
from pathlib import Path
import sqlite3
import sys
from tempfile import TemporaryDirectory
from time import process_time_ns
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / 'src')]
from nyx import hashing, storage
from scripts import probe_deep_history as fixture, verify_store as audit


def sample(shape, size, repeat):
    if shape not in fixture.SHAPES or not 3 <= size <= 256 or not 2 <= repeat <= 10:
        raise ValueError('expected known shape, 3..256 events, 2..10 repetitions')
    version = '3' if shape == 'transitions' else '2'
    walk = audit.references
    calls = scalar = depth = count = 0
    ordered = sha256()

    def track(record, **options):
        nonlocal calls, scalar, depth, count
        calls += 1
        scalar += not isinstance(record, (dict, list))
        # Inner generators are still suspended when a nested ID reaches
        # the caller. Identify the outer call before descending.
        outer = depth == 0
        depth += 1
        try:
            for ref in walk(record, **options):
                if outer:
                    ordered.update(hashing.canonical_json(ref).encode() + b'\n')
                    count += 1
                yield ref
        finally:
            depth -= 1

    with TemporaryDirectory() as work:
        path = Path(work) / 'fixture.sqlite'
        with closing(storage.init_db(path, create=True, indexed_projectors=set())) as db:
            for envelope, payload in fixture.history(shape, size):
                storage.safe_append_event(db, envelope, payload, version)
                if storage.materialize_pending(db, envelope.recorded_at, version) != 1:
                    raise RuntimeError('unexpected publication count')

        def run():
            start = process_time_ns()
            report = audit.verify_store(path, version)
            ms = (process_time_ns() - start) / 1e6
            if not report['ok'] or report['pending']:
                raise RuntimeError('audit failed')
            del report['db']
            return hashing.canonical_json(report), ms

        with patch.object(audit, 'references', track):
            expected, _ = run()
        samples = []
        for _ in range(repeat):
            report, ms = run()
            if report != expected:
                raise RuntimeError('different report')
            samples.append(ms)
    return dict(shape=shape, events=size, projector=version, calls=calls, scalar=scalar,
                references=count, references_sha256=ordered.hexdigest(), cpu_ms=samples,
                report_sha256=sha256(expected.encode()).hexdigest(), python=sys.version.split()[0],
                sqlite=sqlite3.sqlite_version)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--sizes', type=int, nargs='+', required=True)
    parser.add_argument('--repeat', type=int, required=True)
    args = parser.parse_args()
    for n in args.sizes:
        for kind in fixture.SHAPES:
            print(json.dumps(sample(kind, n, args.repeat)), flush=True)
