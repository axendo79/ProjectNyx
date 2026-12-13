"""Standalone timing experiment on synthetic verifier inputs. Never select an alternate digest."""
import argparse
from hashlib import sha256
import json
from pathlib import Path
import sys
from time import process_time_ns
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / 'src')]
from nyx import hashing
from scripts import probe_deep_history as fixture, verify_store as audit


def _control():
    # Equivalent configuration on ordinary values. The bound method has a
    # different signature and call depth. It is not a replacement serializer.
    return json.JSONEncoder(sort_keys=True, separators=(',', ':'), ensure_ascii=False).encode


def sample(shape, size, repeat):
    if (shape not in fixture.SHAPES or type(size) is not int or not 3 <= size <= 256
            or type(repeat) is not int or not 2 <= repeat <= 8):
        raise ValueError('expected a fixture shape, 3..256 events and 2..8 repetitions')
    original = audit.digest
    control = _control()
    nodes = {kind: dict(calls=0, bytes=0, canonical_ns=[0]*repeat,
                        reuse_ns=[0]*repeat, hash_ns=[0]*repeat)
             for kind in ('leaf', 'branch')}
    sequences = {kind: sha256() for kind in nodes}

    def observe(value):
        result = original(value)
        if value.get('format') != 'nyx-map/1' or value.get('kind') not in nodes:
            return result
        kind = value['kind']
        counters = nodes[kind]
        counters['calls'] += 1
        sequences[kind].update(bytes.fromhex(result))
        for i in range(repeat):
            if (i + counters['calls']) % 2:
                start = process_time_ns()
                text = hashing.canonical_json(value)
                mid = process_time_ns()
                alternative = control(value)
                end = process_time_ns()
                counters['canonical_ns'][i] += mid-start
                counters['reuse_ns'][i] += end-mid
            else:
                start = process_time_ns()
                alternative = control(value)
                mid = process_time_ns()
                text = hashing.canonical_json(value)
                end = process_time_ns()
                counters['reuse_ns'][i] += mid-start
                counters['canonical_ns'][i] += end-mid
            if alternative != text:
                raise RuntimeError('encoding mismatch')
            start = process_time_ns()
            computed = hashing._sha256_hex(text)
            counters['hash_ns'][i] += process_time_ns()-start
            if computed != result:
                raise RuntimeError('digest mismatch')
            if i == 0:
                counters['bytes'] += len(text.encode())
        return result

    # In this single-process probe the fixture creates its own disposable
    # store. Only the independent verifier's digest function is instrumented.
    with patch.object(audit, 'digest', observe):
        record = fixture.sample(shape, size)
    for kind, stats in nodes.items():
        stats['sequence'] = sequences[kind].hexdigest()
    return dict(nodes=nodes, **{key: record[key] for key in (
        'python', 'sqlite', 'shape', 'events', 'projector', 'report_sha256', 'tip')})


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--sizes', nargs='+', required=True, type=int)
    parser.add_argument('--repeat', required=True, type=int)
    args = parser.parse_args()
    for size in args.sizes:
        for shape in fixture.SHAPES:
            print(json.dumps(sample(shape, size, args.repeat)), flush=True)
