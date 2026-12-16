"""NEW ADR 0014 §§8–10. Zero denotes an empty prefix, never an event."""
from contextlib import closing

import pytest

from nyx import integrity, storage
from test_event_integrity import entries
from test_reducer_boundary import T2
from test_strict_positions import layout


BEFORE = '2000-01-01T00:00:00+00:00'


def create(source, version, *, publish=True):
    with closing(storage.init_db(source, create=True, indexed_projectors=set())) as db:
        for pair in entries(version)[:3 if publish else 1]:
            storage.safe_append_event(db, *pair, version)
            if publish:
                assert storage.materialize_pending(db, T2, version) == 1


@pytest.mark.parametrize('version', ['0', '1', '2', '3'])
@pytest.mark.parametrize('positions', [(-3, -2, -1), (-2, -1, 0), (-2**63, 2, 3), (0, 2, 3)])
def test_whole_reads_refuse_unrepresentable_prefix_without_closing_snapshot(tmp_path, version, positions):
    source, target = tmp_path / 'source', tmp_path / 'copy'
    create(source, version)
    layout(source, target, positions)
    before = target.read_bytes()
    with closing(storage.open_readonly(target)) as db:
        with pytest.raises(integrity.IntegrityError, match='nonpositive event position'):
            storage.read_all_events(db)
        assert not db.in_transaction
        db.execute('BEGIN')
        db.execute('SAVEPOINT caller')
        with pytest.raises(integrity.IntegrityError, match='nonpositive event position'):
            storage.evaluate_whole_view(db, BEFORE, version)
        db.execute('RELEASE caller')
        assert db.in_transaction and db.total_changes == 0
    assert target.read_bytes() == before


@pytest.mark.parametrize('version', ['1', '2', '3'])
@pytest.mark.parametrize('positions', [(-3, -2, -1), (-2, -1, 0)])
@pytest.mark.parametrize('cutoff', [BEFORE, T2])
def test_recovery_cannot_publish_empty_over_a_nonempty_log(tmp_path, version, positions, cutoff):
    source, target = tmp_path / 'source', tmp_path / 'copy'
    create(source, version)
    layout(source, target, positions)
    before = target.read_bytes()
    with closing(storage.init_db(target, indexed_projectors=set())) as db:
        original = tuple(db.iterdump())
        with pytest.raises(integrity.IntegrityError, match='nonpositive event position'):
            storage.rebuild_projection(db, cutoff, version)
        assert not db.in_transaction
        assert tuple(db.iterdump()) == original
    assert target.read_bytes() == before


@pytest.mark.parametrize('version', ['0', '1', '2', '3'])
def test_first_pending_event_cannot_be_silently_skipped(tmp_path, version):
    source, target = tmp_path / 'source', tmp_path / 'copy'
    create(source, version, publish=False)
    layout(source, target, (0,))
    with closing(storage.init_db(target, indexed_projectors=set())) as db:
        original = tuple(db.iterdump())
        with pytest.raises(integrity.IntegrityError, match='nonpositive event position'):
            storage.materialize_pending(db, T2, version)
        assert tuple(db.iterdump()) == original


@pytest.mark.parametrize('version', ['0', '1', '2', '3'])
@pytest.mark.parametrize('positions', [(1, 2, 3), (1, 2, 7), (2, 3, 4)])
def test_unindexed_older_positive_positions_keep_existing_behavior(tmp_path, version, positions):
    source, target = tmp_path / 'source', tmp_path / 'copy'
    create(source, version)
    layout(source, target, positions)
    with closing(storage.open_readonly(source)) as original:
        expected = storage.read_all_events(original)
    with closing(storage.init_db(target, indexed_projectors=set())) as db:
        assert storage.read_all_events(db) == expected
        if version != '0':
            storage.rebuild_projection(db, T2, version)
            assert db.execute('SELECT log_position FROM derived_progress WHERE projector_version=?',
                              (version,)).fetchone() == (positions[-1],)
