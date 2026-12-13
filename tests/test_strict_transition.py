"""NEW ADR 0036 V7. Offline proof on a distinct snapshot without enrollment."""
from contextlib import closing
from pathlib import Path

import pytest

from nyx import events, storage
from schema_fixtures import schema_five
from test_committed_schema_amendment import schema_four
from test_forward_correction import append
from test_forward_expiry import expiry, simple_log
from test_reducer_boundary import T0, event
from test_store_transition import tool


@pytest.mark.parametrize('reference', ['2', '3'])
def test_physical_snapshot_through_prefix_proof(tmp_path, reference):
    source, target = tmp_path / 'source', tmp_path / 'target'
    if reference == '2':
        schema_four(source)
    else:
        with closing(schema_five(source)) as db:
            log = simple_log()
            for pair in log:
                append(db, pair)
            append(db, event(events.CANDIDATE_EXPIRED, expiry(['c-a']), 3, log[-1], occurred_at=T0))
    before = source.read_bytes()
    result = tool().transition_strict_copy(source, target, projector_version='4', reference=reference)
    assert result['source_schema'] == (4 if reference == '2' else 5)
    assert result['backup_sha256'] == tool().file_hash(result['backup'])
    assert source.read_bytes() == before
    with closing(storage.open_readonly(Path(result['backup']))) as backup, closing(storage.open_readonly(target)) as db:
        assert storage.read_all_events(backup) == storage.read_all_events(db)
        assert storage.read_snapshot(db, '4').log_position == result['positions_verified'] > 0
        assert db.execute('SELECT * FROM o3_builds').fetchall() == []
        assert storage.read_snapshot(db, reference).complete() == storage.read_snapshot(backup, reference).complete()


@pytest.mark.parametrize('version,reference', [('3', '2'), ('4', None), ('4', '1')])
def test_explicit_selection_before_copy(tmp_path, version, reference):
    with pytest.raises(ValueError):
        tool().transition_strict_copy(tmp_path / 'source', tmp_path / 'target',
                                      projector_version=version, reference=reference)
    assert not list(tmp_path.iterdir())
