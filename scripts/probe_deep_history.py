"""Offline PR 29 workload shapes. Build only fresh disposable schema-6 stores."""
import argparse
from contextlib import closing
from datetime import datetime, timedelta, timezone
import hashlib
import json
from pathlib import Path
import sqlite3
from statistics import median
import sys
from tempfile import TemporaryDirectory
from time import perf_counter

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'src'))

from nyx import events, hashing, storage
from scripts.verify_store import verify_store

START = datetime(2026, 7, 13, tzinfo=timezone.utc)
SHAPES = ('concentrated', 'spread', 'transitions')


def history(shape, size):
    """Synthetic IDs and 200-byte values follow the PR 29 fixture at c933dbe."""
    previous = None
    for i in range(size):
        stamp = (START + timedelta(seconds=i)).isoformat()
        if i == 0:
            kind = events.ENTITY_MENTION_RECORDED
            data = dict(mention_id='m-000000', subject_id='s-000000',
                        text='fixture 0', link_state='constitutive')
        else:
            group = (i - 1) // 5 if shape == 'spread' else 0
            claim = dict(mention_id='m-000000', subject_id='s-000000', belief_id=f'b-{group:06d}',
                         property_id=f'fixture.value.{group}' if shape == 'spread' else 'fixture.value',
                         claim_candidate_id=f'c-{i:06d}', value='x' * 200, verifiability='externally_checkable')
            if shape == 'transitions' and i >= 2:
                kind = events.CANDIDATE_REPLACED
                data = dict(claim=claim, targets=[f'c-{i-1:06d}'],
                            basis=dict(kind='stated', statement='deterministic replacement'))
            else:
                kind = events.OBSERVATION_RECORDED
                data = dict(claims=[claim])
        pair = events.build_event(event_id=f'e-{i:06d}', event_type=kind,
            origin_type='observed', source=dict(actor_id='deephist-synthetic', config={}),
            source_class='direct_observation', occurred_at=stamp, recorded_at=stamp,
            payload=data, prev_event_hash=previous, entity_refs=['s-000000'])
        previous = pair[0].event_hash
        yield pair


def sample(shape, size):
    if shape not in SHAPES or size < 3:
        raise ValueError('known shape and at least three events required')
    version = '3' if shape == 'transitions' else '2'
    timings = []
    with TemporaryDirectory(prefix='nyx-deep-') as directory:
        path = Path(directory) / 'store'
        with closing(storage.init_db(path, create=True, indexed_projectors=set())) as db:
            for envelope, body in history(shape, size):
                start = perf_counter()
                storage.safe_append_event(db, envelope, body, version)
                if storage.materialize_pending(db, envelope.recorded_at, version) != 1:
                    raise RuntimeError('expected one new publication')
                timings.append(perf_counter() - start)
            tip = storage.last_event_hash(db)
        start = perf_counter()
        report = verify_store(path, version)
        elapsed = perf_counter() - start
        if not report['ok'] or report['pending']:
            raise RuntimeError(report)
        del report['db']
        signature = hashlib.sha256(hashing.canonical_json(report).encode()).hexdigest()
        return dict(shape=shape, events=size, projector=version, tip=tip, report_sha256=signature,
                    inventory=report['merkle_inventory'], append_publish_last64_median_s=median(timings[-64:]),
                    verify_s=elapsed, python=sys.version.split()[0], sqlite=sqlite3.sqlite_version)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--sizes', type=int, nargs='+', default=[32, 64])
    parser.add_argument('--shapes', choices=SHAPES, nargs='+', default=SHAPES)
    args = parser.parse_args()
    for shape in args.shapes:
        for size in args.sizes:
            print(json.dumps(sample(shape, size)), flush=True)
