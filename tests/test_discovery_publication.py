"""NEW ADR 0037 O9, A7/A10/A11. Synthetic joint publication and recovery."""
from contextlib import closing
import sqlite3

import pytest

from nyx import discovery_index, storage
from test_discovery_membership import history
from test_reducer_boundary import T2


@pytest.mark.parametrize('version', ['2', '3'])
def test_joint_publication_every_prefix_and_disable(tmp_path, version):
    path = tmp_path / 'db'
    with closing(storage.init_db(path, create=True, indexed_projectors={version})) as db:
        discovery_index.reconcile(db, as_of=T2)
        for i, pair in enumerate(history(), 1):
            storage.safe_append_event(db, *pair, version)
            assert db.execute('SELECT log_position FROM o3_builds').fetchone() == (i-1,)
            storage.materialize_pending(db, T2, version)
            expected = discovery_index.membership(storage.read_snapshot(db, version), projector_version=version)
            for table, rows in expected.items():
                assert db.execute(f'SELECT * FROM o3_{table} ORDER BY 2').fetchall() == rows
            assert db.execute('SELECT log_position FROM o3_builds').fetchone() == (i,)
        before = storage.read_snapshot(db, version).complete()
        log = storage.read_all_events(db)
    with closing(storage.init_db(path, indexed_projectors=set())) as db:
        assert db.execute('SELECT count(*) FROM o3_builds').fetchone() == (1,)
        discovery_index.reconcile(db, as_of=T2)
        for table in ('subjects', 'mentions', 'beliefs', 'builds'):
            assert db.execute(f'SELECT * FROM o3_{table}').fetchall() == []
        assert storage.read_snapshot(db, version).complete() == before
        assert storage.read_all_events(db) == log


@pytest.mark.parametrize('table', ['o3_mentions', 'o3_subjects', 'o3_builds', 'derived_progress',
                                   'committed_nodes', 'committed_roots'])
def test_publication_failure_after_write_and_recovery(tmp_path, table):
    with closing(storage.init_db(tmp_path / 'db', create=True, indexed_projectors={'2'})) as db:
        discovery_index.reconcile(db, as_of=T2)
        storage.safe_append_event(db, *history()[0], '2')
        before = tuple(db.iterdump())
        hits = []
        db.create_function('witness', 0, lambda: hits.append(True))
        action = 'UPDATE' if table == 'o3_builds' else 'INSERT'
        db.execute(f"""CREATE TEMP TRIGGER fault AFTER {action} ON {table} BEGIN
                    SELECT witness(); SELECT raise(ABORT,'injected'); END""")
        with pytest.raises(sqlite3.IntegrityError, match='injected'):
            storage.materialize_pending(db, T2, '2')
        assert hits == [True]
        assert tuple(db.iterdump()) == before
        db.execute('DROP TRIGGER fault')
        assert storage.materialize_pending(db, T2, '2') == 1
        assert db.execute('SELECT log_position FROM o3_builds').fetchone() == (1,)


def test_reconciliation_loss_and_rebuild_isolation(tmp_path):
    with closing(storage.init_db(tmp_path / 'db', create=True, indexed_projectors={'2','3'})) as db:
        discovery_index.reconcile(db, as_of=T2)
        storage.safe_append_event(db, *history()[0], '2')
        storage.materialize_pending(db, T2, '2')
        storage.materialize_pending(db, T2, '3')
        with db:
            db.execute("DELETE FROM o3_builds WHERE projector_version='2'")
            db.execute("DELETE FROM o3_mentions WHERE projector_version='2'")
        before = tuple(db.iterdump())
        with pytest.raises(RuntimeError):
            storage.safe_append_event(db, *history()[1], '2')
        assert tuple(db.iterdump()) == before
        assert storage.safe_append_event(db, *history()[0], '2') is False
        discovery_index.reconcile(db, as_of=T2)
        assert db.execute('SELECT projector_version FROM o3_mentions ORDER BY 1').fetchall() == [('2',), ('3',)]
