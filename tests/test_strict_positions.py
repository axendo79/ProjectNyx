"""NEW ADR 0036 S6/V5. Independent raw coverage including pending positions."""
from contextlib import closing
import json
import sqlite3

import pytest

from nyx import discovery_index, integrity, raw_projection, storage
from scripts import agent_demo, agent_memory, verify_store


AT = '2026-11-03T00:00:00+00:00'
MESSAGE = 'non-contiguous event positions'


def history(path, version, *, indexed):
    with closing(storage.init_db(path, create=True, indexed_projectors={version} if indexed else set(),
                                 clock=lambda: AT)) as db:
        discovery_index.reconcile(db, as_of=AT)
        owner = agent_memory.identity('sensor', version if version == '4' else '3')
        for i, fields in enumerate(list(agent_demo.submissions().values())[:3]):
            args = fields.copy()
            del args['op']
            pair = agent_memory.prepare(owner, 'probe', **args)
            storage.append_submission(db, pair, version)
            if i < 2:
                assert storage.materialize_pending(db, AT, version) == 1


def layout(source, target, positions, *, damage=False):
    # Build a new disposable database. Keep original rows and triggers intact.
    with closing(sqlite3.connect(source.as_uri() + '?mode=ro', uri=True)) as src, closing(sqlite3.connect(target, autocommit=True)) as db:
        columns = ','.join(row[1] for row in src.execute('PRAGMA table_info(events)'))
        rows = src.execute('SELECT * FROM events ORDER BY rowid').fetchall()
        prefix = 'INSERT INTO "events" VALUES('
        index = 0
        for line in src.iterdump():
            if line.startswith(prefix):
                assert line[len(prefix):].startswith(repr(rows[index][0]) + ',')
                line = f'INSERT INTO "events" (rowid,{columns}) VALUES({positions[index]},' + line[len(prefix):]
                index += 1
            db.execute(line)
        assert index == len(positions) == len(rows)
        assert db.execute('SELECT * FROM events ORDER BY rowid').fetchall() == rows
        assert db.execute('SELECT rowid FROM events ORDER BY rowid').fetchall() == [(p,) for p in positions]
        for query in ('SELECT * FROM payloads ORDER BY event_id',
                      "SELECT name,sql FROM sqlite_master WHERE type='trigger' ORDER BY name"):
            assert db.execute(query).fetchall() == src.execute(query).fetchall()
        assert db.execute('PRAGMA integrity_check').fetchall() == [('ok',)]
        assert not db.execute('PRAGMA foreign_key_check').fetchall()
        if damage:
            db.execute("UPDATE payloads SET ciphertext='{}' WHERE event_id=?", (rows[-1][0],))
        db.execute('PRAGMA journal_mode=WAL')
        return [row[0] for row in rows]


def independent(monkeypatch):
    def trap(*args, **kwargs):
        pytest.fail('production path used by independent verification')

    for module, name in [(storage, '_load_unverified_raw_pairs'), (storage, 'read_raw_events'),
                         (raw_projection, 'project_snapshot'), (integrity, 'decode_recorded'),
                         (discovery_index, 'publish_delta')]:
        monkeypatch.setattr(module, name, trap)


def audit(path, version, indexed):
    before = path.read_bytes()
    report = verify_store.Report(path, version)
    with closing(storage.open_readonly(path)) as db:
        verify_store.verify_connection(db, version, report)
        assert db.in_transaction and db.total_changes == 0
    result = report.result()
    assert result == verify_store.verify_store(path, version)
    if indexed:
        assert result == verify_store.verify_discovery(path, projector_version=version)
    assert path.read_bytes() == before
    return result


@pytest.mark.parametrize('indexed', [False, True])
@pytest.mark.parametrize('positions', [(1, 2, 7), (0, 2, 3), (-1, 2, 3), (2, 3, 4), (1, 3, 4)])
def test_strict_audit_requires_every_position(tmp_path, indexed, positions, monkeypatch, capsys):
    source, target = tmp_path / 'source', tmp_path / 'copy'
    history(source, '4', indexed=indexed)
    original = source.read_bytes()
    ids = layout(source, target, positions)
    with closing(storage.open_readonly(target)) as db, pytest.raises(integrity.IntegrityError, match=MESSAGE):
        storage.read_raw_events(db, projector_version='4')
    independent(monkeypatch)
    result = audit(target, '4', indexed)
    assert not result['ok']
    first = next(i for i, pos in enumerate(positions) if i + 1 != pos)
    assert [f for f in result['failures'] if f['message'] == MESSAGE] == [
        dict(check='coverage', location=ids[first], message=MESSAGE)]
    assert result['freshness'] == dict(state='unknown', applied_position=2,
                                        append_position=positions[-1], unpublished_events=None)
    assert verify_store.main(['--db', str(target), '--projector', '4', '--json']) == 1
    assert json.loads(capsys.readouterr().out) == result
    assert source.read_bytes() == original


@pytest.mark.parametrize('indexed', [False, True])
def test_valid_tied_pending_report(tmp_path, indexed, monkeypatch):
    source, target = tmp_path / 'source', tmp_path / 'copy'
    history(source, '4', indexed=indexed)
    ids = layout(source, target, (1, 2, 3))
    independent(monkeypatch)
    result = audit(target, '4', indexed)
    assert result == dict(audit(source, '4', indexed), db=str(target))
    assert result['ok'] and result['event_count'] == 3
    assert result['freshness'] == dict(state='unpublished', applied_position=2,
                                        append_position=3, unpublished_events=1)
    assert [item['location'] for item in result['pending']] == ids[-1:]


def test_position_failure_does_not_hide_other_damage(tmp_path, monkeypatch):
    source, target = tmp_path / 'source', tmp_path / 'copy'
    history(source, '4', indexed=True)
    layout(source, target, (1, 2, 7), damage=True)
    independent(monkeypatch)
    failures = audit(target, '4', True)['failures']
    assert any(f['message'] == MESSAGE for f in failures)
    assert any(f['check'] == 'payload_hash' for f in failures)
