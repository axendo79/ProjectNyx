"""NEW ADR 0014 §§8–10. Even a matching checkpoint cannot prove a valid origin."""
from contextlib import closing
import sqlite3

import pytest

from nyx import integrity, storage
from scripts import verify_store
from test_replay_origin import create
from test_strict_positions import MESSAGE, audit, independent, layout


@pytest.mark.parametrize('version', ['0', '1', '2', '3'])
@pytest.mark.parametrize('first', [0, -1, -(2**63)])
def test_nonpositive_first_event_with_valid_checkpoint(tmp_path, version, first, monkeypatch):
    source, target = tmp_path / 'source', tmp_path / 'copy'
    create(source, version)
    ids = layout(source, target, (first, 2, 3))
    with closing(storage.open_readonly(target)) as db:
        with pytest.raises(integrity.IntegrityError, match='nonpositive event position'):
            storage.read_all_events(db)
    independent(monkeypatch)
    result = audit(target, version, False)
    assert not result['ok']
    assert result['failures'] == [dict(check='coverage', location=ids[0], message=MESSAGE)]
    assert result['freshness'] == dict(state='unknown', applied_position=3, append_position=3,
                                       unpublished_events=None)
    if version in ('2', '3'):
        required = verify_store.verify_discovery(target, projector_version=version)
        assert sum(f['message'] == MESSAGE for f in required['failures']) == 1


@pytest.mark.parametrize('positions', [(-3, -2, -1), (-2, -1, 0), (-1, 2, 3), (0, 2, 3)])
def test_missing_legacy_checkpoint_cannot_mask_corrupt_start(tmp_path, positions, monkeypatch):
    source, target = tmp_path / 'source', tmp_path / 'copy'
    create(source, '0')
    with closing(sqlite3.connect(source, autocommit=True)) as db:
        assert db.execute('DELETE FROM derived_progress').rowcount == 1
    ids = layout(source, target, positions)
    independent(monkeypatch)
    control = audit(source, '0', False)
    assert control['ok'] and control['freshness']['state'] == 'unknown'
    result = audit(target, '0', False)
    assert not result['ok'] and result['unchecked'] == control['unchecked']
    assert result['failures'] == [dict(check='coverage', location=ids[0], message=MESSAGE)]
    assert result['freshness']['state'] == 'unknown'


@pytest.mark.parametrize('version', ['0', '1', '2', '3'])
def test_unindexed_positive_gaps_before_checkpoint_retain_audit(tmp_path, version, monkeypatch):
    source, target = tmp_path / 'source', tmp_path / 'copy'
    create(source, version)
    layout(source, target, (2, 3, 4))
    with closing(sqlite3.connect(target, autocommit=True)) as db:
        assert db.execute('UPDATE derived_progress SET log_position=4').rowcount == 1
    independent(monkeypatch)
    result = audit(target, version, False)
    assert result['ok']
    assert result['freshness'] == dict(state='current', applied_position=4, append_position=4,
                                       unpublished_events=0)
