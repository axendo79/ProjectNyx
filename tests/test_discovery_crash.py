"""NEW ADR 0037 A11. Kill an actual child after a witnessed synthetic write."""
from contextlib import closing
from dataclasses import asdict
import json
import os
from pathlib import Path
from queue import Queue
import subprocess
import sys
from threading import Thread

import pytest

from nyx import discovery_index, ingestion, storage
from scripts.verify_store import verify_discovery
from test_forward_expiry import canonical_order_log
from test_reducer_boundary import T2
from test_strict_writer import strict_request


CHILD = """
import json, os, sys
from nyx import discovery_index, storage, writer
path, point, at = sys.argv[1:]
env, body = json.loads(sys.stdin.readline())
request = writer.EventRequest(**env), writer.PayloadRequest(**body)
db = storage.init_db(path, indexed_projectors={'4'}, clock=lambda: at)
discovery_index.reconcile(db, as_of=at)
def stop():
    print(json.dumps([os.getpid(), point, db.in_transaction]), flush=True)
    sys.stdin.read()
    raise RuntimeError('process resumed unexpectedly')
db.create_function('witness', 0, stop)
if point not in ('after_append', 'after_publication', 'rebuild'):
    action = 'UPDATE' if point in ('o3_builds','derived_progress') else 'INSERT'
    db.execute(f'CREATE TEMP TRIGGER pause AFTER {action} ON {point} BEGIN SELECT witness(); END')
storage.append_submission(db, request, '4')
if point == 'after_append': stop()
if point == 'rebuild':
    db.execute('CREATE TEMP TRIGGER pause AFTER DELETE ON o3_mentions BEGIN SELECT witness(); END')
    storage.rebuild_projection(db, at, '4')
else:
    storage.materialize_pending(db, at, '4')
if point == 'after_publication': stop()
raise AssertionError('target not reached')
"""


@pytest.mark.parametrize('point, number', [
    ('events', 0), ('payloads', 0), ('after_append', 0), ('o3_subjects', 0),
    ('o3_mentions', 0), ('committed_nodes', 0), ('committed_roots', 0),
    ('o3_beliefs', 1), ('projected_beliefs', 1), ('candidate_relations', 2),
    ('o3_builds', 1), ('derived_progress', 1), ('rebuild', 1), ('after_publication', 2),
])
def test_actual_process_death_and_exact_recovery(tmp_path, point, number):
    path = tmp_path / 'crash.db'
    requests = [strict_request(pair) for pair in canonical_order_log(canonical=True)]
    with closing(storage.init_db(path, create=True, indexed_projectors={'4'}, clock=lambda: T2)) as db:
        discovery_index.reconcile(db, as_of=T2)
        for pair in requests[:number]:
            ingestion.submit(db, pair, T2, '4')
    env = dict(os.environ, PYTHONPATH=str(Path(__file__).resolve().parents[1] / 'src'))
    proc = subprocess.Popen([sys._base_executable, '-B', '-c', CHILD, str(path), point, T2],
                            stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                            env=env, text=True)
    ready = Queue()
    try:
        proc.stdin.write(json.dumps([asdict(part) for part in requests[number]]) + '\n')
        proc.stdin.flush()
        Thread(target=lambda: ready.put(proc.stdout.readline()), daemon=True).start()
        line = ready.get(timeout=45)
        assert line, proc.communicate(timeout=10)
        assert json.loads(line) == [proc.pid, point, point not in ('after_append', 'after_publication')]
        proc.kill()
        assert proc.wait(timeout=15) != 0
    finally:
        if proc.poll() is None:
            proc.kill()
        proc.communicate(timeout=15)
    committed = number + (point not in ('events', 'payloads'))
    published = number + (point == 'after_publication')
    with closing(storage.init_db(path, indexed_projectors={'4'}, clock=lambda: T2)) as db:
        assert db.execute('SELECT count(*) FROM events').fetchone() == (committed,)
        assert db.execute('SELECT log_position FROM o3_builds').fetchone() == (published,)
        assert storage.read_snapshot(db, '4').log_position == published
        if committed > number:
            retained = storage.read_raw_events(db, projector_version='4')[-1]
            assert ingestion.submit(db, requests[number], T2, '4') == retained
            assert db.execute('SELECT log_position FROM o3_builds').fetchone() == (published,)
        discovery_index.reconcile(db, as_of=T2)
        result = ingestion.submit(db, requests[number], T2, '4')
        assert result == storage.read_raw_events(db, projector_version='4')[-1]
        assert db.execute('SELECT count(*) FROM events').fetchone() == (number + 1,)
        assert db.execute('SELECT log_position FROM o3_builds').fetchone() == (number + 1,)
    audit = verify_discovery(path, projector_version='4')
    assert audit['ok'], audit['failures']
