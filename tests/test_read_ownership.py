"""Read-only helpers must not carry their own snapshot into the next call."""
from contextlib import closing
import pytest

from nyx import integrity, report_importer, storage
from test_reducer_boundary import event, mention, T2
from nyx.events import ENTITY_MENTION_RECORDED


def completion(db):
    return report_importer.check_completion(db, {'associations': [], 'requests': []},
                                            projector_version='2')['publication']['log_position']


@pytest.mark.parametrize('read', [
    lambda db, pair: storage.read_store_metadata(db)['event_count'],
    lambda db, pair: int(storage.read_projection_status(db, '2')['derived_progress'] is not None),
    lambda db, pair: int(storage.find_recorded_event(db, pair[0].idempotency_key) is not None),
    lambda db, pair: len(storage.read_all_events(db)),
    lambda db, pair: completion(db),
], ids=['metadata', 'progress', 'retained', 'log', 'completion'])
@pytest.mark.parametrize('caller', [True, False])
def test_advance_after_read(tmp_path, read, caller):
    path = tmp_path / 'db'
    pair = event(ENTITY_MENTION_RECORDED, mention())
    with closing(storage.init_db(path, create=True, indexed_projectors=set())) as owner, \
            closing(storage.open_readonly(path)) as reader:
        reader.autocommit = True
        if caller:
            reader.execute('SAVEPOINT caller')
        assert read(reader, pair) == 0
        storage.safe_append_event(owner, *pair, '2')
        storage.materialize_pending(owner, T2, '2')
        if caller:
            assert read(reader, pair) == 0
            reader.execute('ROLLBACK TO caller')
            reader.execute('RELEASE caller')
        assert read(reader, pair) == 1
        assert not reader.in_transaction and reader.total_changes == 0


def test_legacy_status_on_autocommit_writer(tmp_path):
    with closing(storage.init_db(tmp_path / 'db', create=True, indexed_projectors=set())) as db:
        db.autocommit = True
        assert storage.read_belief_status(db, 'missing', '0')['belief'] is None
        assert not db.in_transaction
        assert storage.materialize_pending(db, T2, '0') == 0


@pytest.mark.parametrize('caller', [True, False])
def test_failed_completion_releases_only_owned_snapshot(tmp_path, caller):
    with closing(storage.init_db(tmp_path / 'db', create=True, indexed_projectors=set())) as db:
        db.autocommit = True
        storage.safe_append_event(db, *event(ENTITY_MENTION_RECORDED, mention()), '2')
        if caller:
            db.execute('SAVEPOINT caller')
        with pytest.raises(integrity.IntegrityError, match='exact log tip'):
            completion(db)
        assert db.in_transaction is caller
        if caller:
            db.execute('ROLLBACK TO caller')
            db.execute('RELEASE caller')
