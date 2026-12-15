"""Crash the recovery itself on a verified disposable copy, including during rebuild."""
from collections import Counter
from contextlib import closing
import json
from pathlib import Path
import subprocess
from unittest.mock import patch

import pytest

from nyx import discovery_index, storage, writer
from scripts import agent_memory as memory, local_demo as demo, local_memory as local
from scripts import local_recovery as recovery, local_transport as wire
from test_local_crash_recovery import assert_history, inspect, request as frame


# Process-local observation of real SQLite changes. No failpoint in the service.
CHILD = """
import json, os, sys
sys.path.insert(0, sys.argv.pop(1))
from scripts import local_memory as local
from nyx import discovery_index as index
stage = sys.argv.pop(1)
clear, publish, reconcile = index._clear, index.publish_delta, index.reconcile

def exit_at(conn):
    def one(sql):
        return conn.execute(sql).fetchone()[0]
    print(json.dumps([conn.in_transaction, one('SELECT COUNT(*) FROM events'),
                      one('SELECT MAX(log_position) FROM derived_progress'),
                      one('SELECT MAX(log_position) FROM o3_builds'),
                      one('SELECT COUNT(*) FROM candidate_relations')]), file=sys.stderr, flush=True)
    os._exit(81)

def clearing(conn, version):
    clear(conn, version)
    if stage == 'cleared' and version in conn.indexed_projectors:
        exit_at(conn)

def publishing(conn, delta, position, *, projector_version):
    publish(conn, delta, position, projector_version=projector_version)
    if stage == 'partial' and position == 2:
        exit_at(conn)

def rebuilding(conn, *, as_of):
    if stage == 'commit':
        conn.set_trace_callback(lambda sql: exit_at(conn) if sql == 'COMMIT' else None)
    reconcile(conn, as_of=as_of)
    if stage == 'reply':
        exit_at(conn)

index._clear, index.publish_delta, index.reconcile = clearing, publishing, rebuilding
sys.exit(local.main())
"""


def path(home):
    return local.store(home, 'observer') / memory.DB


def contents(db):
    # Compare logical rows including multiplicity through permitted SELECTs.
    # iterdump also issues a pragma outside the read-only allowlist.
    rows = {}
    for name, in db.execute("SELECT name FROM sqlite_schema WHERE type='table'"):
        quoted = '"' + name.replace('"', '""') + '"'
        rows[name] = Counter(db.execute('SELECT * FROM ' + quoted))
    return rows


def image(home):
    with closing(storage.open_readonly(path(home))) as db:
        db.execute('BEGIN')
        return contents(db)


def layer_a(db):
    return tuple(tuple(db.execute(f'SELECT rowid,* FROM {table} ORDER BY rowid'))
                 for table in ('events', 'payloads'))


def restore(source, digest, target):
    result = recovery.restore_backup(source, 'observer', 'incident', target,
                                     max_db_bytes=64*1024*1024, expected_sha256=digest)
    assert result['restored'] and result['expected_sha256_checked']
    assert result['stale'] and result['published'] == 3 and result['tip'] == 4


@pytest.fixture(scope='module', params=['3', '4'])
def incident(tmp_path_factory, request):
    version = request.param
    root = tmp_path_factory.mktemp('recovery')
    source, control = root / 'source', root / 'control'
    config = local.initialize(source, {'observer': version}, 'compact')
    key = local.keyfile(source / 'keys/write-observer.key')
    raw = wire.encode(frame(version, 'evening', 'reading', 'other', 'fix'))
    with patch.object(writer, 'clock_now', return_value='2026-10-10T16:00:00+00:00'):
        with local.exclusive(source), local.Supervisor(source, config).serving() as app:
            assert app.dispatch(key, wire.encode(frame(version, 'morning', 'label')))['status'] == 'ok'
            publish = storage.materialize_pending

            def interrupted(conn, cutoff, selected):
                if conn.execute('SELECT COUNT(*) FROM events').fetchone() == (4,):
                    raise RuntimeError('synthetic failure before publication')
                return publish(conn, cutoff, selected)

            with patch.object(storage, 'materialize_pending', interrupted):
                assert app.dispatch(key, raw)['uncertain_index'] == 2
    original = inspect(source, raw)
    assert [row['state'] for row in original['entries']] == ['published', 'published', 'pending']
    with closing(storage.open_readonly(path(source))) as reader:
        reader.execute('BEGIN')
        pending, log = contents(reader), layer_a(reader)
    with local.exclusive(source):
        digest = local.offline(source, config, 'backup', 'observer', 'incident')['sha256']
    restore(source, digest, control)
    with local.exclusive(control) as current:
        local.offline(control, current, 'recover', 'observer')
    return version, source, digest, raw, original, pending, log, image(control)


@pytest.mark.parametrize('stage,inside', [
    ('cleared', [True, 4, 3, None, 0]),
    ('partial', [True, 4, 2, 2, 0]),
    ('commit', [True, 4, 4, 4, 1]),
    ('reply', [False, 4, 4, 4, 1]),
])
def test_repeat_recovery_preserves_log_and_one_complete_publication(incident, stage, inside, tmp_path):
    version, source, digest, raw, original, pending, log, expected = incident
    target = tmp_path / 'recovering'
    restore(source, digest, target)
    assert image(target) == pending != expected
    with closing(storage.open_readonly(path(target))) as reader:
        reader.execute('BEGIN')
        assert layer_a(reader) == log
        assert len({row[0] for row in reader.execute('SELECT recorded_at FROM events')}) == 1
        prior = discovery_index.anchor(reader, projector_version=version)
        assert prior[0] == 3
        child = subprocess.run([demo.PYTHON, '-IBS', '-c', CHILD, Path(local.__file__).resolve().parents[1],
                                stage, 'recover', '--home', target, '--agent', 'observer'],
                               capture_output=True, timeout=90, cwd=tmp_path)
        assert child.returncode == 81 and not child.stdout
        assert json.loads(child.stderr) == inside
        assert discovery_index.anchor(reader, projector_version=version) == prior
        assert contents(reader) == pending
        assert image(target) == (expected if stage == 'reply' else pending)
    published = 4 if stage == 'reply' else 3
    assert inspect(target, raw)['published'] == published
    assert_history(target, 4, published, original)

    # The missing reply alone cannot tell us whether recovery committed.
    demo.cli('recover', '--home', target, '--agent', 'observer')
    assert image(target) == expected
    with closing(storage.open_readonly(path(target))) as reader:
        reader.execute('BEGIN')
        assert layer_a(reader) == log
    assert inspect(target, raw)['status'] == 'ok'
    assert_history(target, 4, 4, original)
    assert inspect(source, raw) == original
    with closing(storage.open_readonly(path(source))) as reader:
        reader.execute('BEGIN')
        assert contents(reader) == pending and layer_a(reader) == log
    assert memory.checksum(source / 'archives/agent-observer/copy-incident' / memory.DB) == digest
