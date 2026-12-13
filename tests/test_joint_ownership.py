"""NEW from ADR 0036 S5/V3/V4. All stores are disposable."""
from contextlib import closing
from dataclasses import replace

import pytest

from nyx import discovery_index, ingestion, integrity, storage
from test_reducer_boundary import T2


def mention(db):
    return ingestion.prepare_mention(db, mention_id='m', subject_id='s', text='text',
        source={'actor_id': 'test'}, source_class='synthetic', occurred_at='2026-07-13T11:00:00Z',
        origin_type='observed', event_id='event')


@pytest.mark.parametrize('version', ['2', '3'])
@pytest.mark.parametrize('restart', [False, True])
def test_exact_retry_does_not_publish_or_require_readiness(tmp_path, version, restart):
    path = tmp_path / 'store'
    with closing(storage.init_db(path, create=True, indexed_projectors={version})) as db:
        discovery_index.reconcile(db, as_of=T2)
        request = mention(db)
        recorded = storage.append_submission(db, request, version)
        if not restart:
            before = tuple(db.iterdump())
            assert ingestion.submit(db, request, T2, version) == recorded
            assert tuple(db.iterdump()) == before
            return
        with db:
            db.execute('DELETE FROM o3_builds')
    with closing(storage.init_db(path, indexed_projectors={version})) as db:
        before = tuple(db.iterdump())
        assert ingestion.submit(db, request, T2, version) == recorded
        assert tuple(db.iterdump()) == before


@pytest.mark.parametrize('caller', [False, True])
def test_retrieval_owns_only_its_read_transaction(tmp_path, caller):
    path = tmp_path / 'store'
    with closing(storage.init_db(path, create=True, indexed_projectors=set())) as db:
        request = mention(db)
        recorded = storage.append_submission(db, request, '3')
        storage.materialize_pending(db, T2, '4')
    with closing(storage.open_readonly(path)) as reader:
        reader.autocommit = True
        if caller:
            reader.execute('SAVEPOINT outer_read')
        assert storage.retrieve_submission(reader, request, projector_version='4') == recorded
        assert reader.in_transaction == caller
        with pytest.raises(integrity.IntegrityError):
            storage.retrieve_submission(reader, (request[0], replace(request[1],
                ciphertext=request[1].ciphertext+' ')), projector_version='4')
        assert reader.in_transaction == caller
        assert storage.read_snapshot(reader, '4').log_position == 1
        assert reader.in_transaction == caller
        if caller:
            reader.execute('ROLLBACK TO outer_read')
            reader.execute('RELEASE outer_read')
        assert not reader.in_transaction


def test_explicit_writer_durability_and_rollback(tmp_path):
    import sqlite3
    from test_strict_writer import strict_request
    from test_event_integrity import entries

    path = tmp_path / 'store'
    with closing(storage.init_db(path, create=True, indexed_projectors={'4'})) as db:
        db.autocommit = True
        db.execute('SAVEPOINT caller')
        with pytest.raises(RuntimeError, match='own transaction'):
            discovery_index.reconcile(db, as_of=T2)
        db.execute('RELEASE caller')
        discovery_index.reconcile(db, as_of=T2)
        assert not db.in_transaction
        recorded = storage.append_submission(db, strict_request(entries('2')[0]), '4')
        assert not db.in_transaction
        db.execute("""CREATE TEMP TRIGGER stop_publish AFTER INSERT ON o3_mentions
                      BEGIN SELECT RAISE(ABORT, 'stop publish'); END""")
        with pytest.raises(sqlite3.IntegrityError, match='stop publish'):
            storage.materialize_pending(db, T2, '4')
        assert not db.in_transaction
        with closing(storage.open_readonly(path)) as reader:
            assert storage.read_raw_events(reader, projector_version='4') == [recorded]
            assert reader.execute('SELECT log_position FROM o3_builds').fetchone() == (0,)
        db.execute('DROP TRIGGER stop_publish')
        assert storage.materialize_pending(db, T2, '4') == 1
        assert not db.in_transaction
