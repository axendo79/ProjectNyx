"""NEW ADR 0037 O10/A7. Independent complete inventory at a published prefix."""
from contextlib import closing

import pytest

from nyx import discovery, discovery_index, storage, raw_projection, strict_payload
from scripts import verify_store
from test_discovery_membership import history
from test_reducer_boundary import T2


@pytest.mark.parametrize('version', ['2', '3', '4'])
@pytest.mark.parametrize('damage', [
    "DELETE FROM o3_mentions WHERE mention_id='second'",
    "UPDATE o3_mentions SET mention_id='other',mention_key=x'6F74686572' WHERE mention_id='first'",
    "UPDATE o3_mentions SET subject_id='second' WHERE mention_id='first'",
    "UPDATE o3_subjects SET lifecycle_status='historical' WHERE subject_id='first'",
    "UPDATE o3_beliefs SET property_key=x'00' WHERE belief_id='first'",
    "UPDATE o3_builds SET event_hash='bad'",
    "INSERT INTO o3_subjects SELECT projector_version,'orphan',x'6F','historical','m','e' FROM o3_builds",
    "DELETE FROM o3_builds",
])
def test_complete_audit_ignores_production_paths(tmp_path, monkeypatch, version, damage):
    path = tmp_path / 'db'
    with closing(storage.init_db(path, create=True, indexed_projectors={version})) as db:
        discovery_index.reconcile(db, as_of=T2)
        for pair in history():
            storage.safe_append_event(db, *pair, '2')
            storage.materialize_pending(db, T2, '2')
        discovery_index.reconcile(db, as_of=T2)
        def forbidden(*args, **kwargs):
            raise AssertionError('production path consulted')
        for module, name in [(discovery, '_page'), (discovery_index, 'membership'),
                             (discovery_index, 'anchor'), (raw_projection, '_delta'),
                             (strict_payload, 'check_keys'), (storage, '_read_snapshot')]:
            monkeypatch.setattr(module, name, forbidden)
        result = verify_store.verify_discovery(path, projector_version=version)
        assert result['ok'], result['failures']
        with db:
            assert db.execute(damage).rowcount == 1
        report = verify_store.verify_discovery(path, projector_version=version)
        assert not report['ok']
        assert any(f['location'].startswith('o3_') for f in report['failures'])
