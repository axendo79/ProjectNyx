"""NEW ADR 0036 S7/T7 independent read-only diagnostic cases."""
from contextlib import closing
from dataclasses import replace

import pytest

from nyx import storage
from test_event_integrity import entries
from test_reducer_boundary import T2


def test_historical_findings_do_not_change_replay_or_storage(tmp_path):
    from nyx.payload_audit import audit
    path = tmp_path / 'db'
    with closing(storage.init_db(path, create=True, indexed_projectors=set())) as db:
        for env, body in entries('2'):
            key = 'text' if env.event_id == 'e-1' else 'claims'
            raw = '{"' + key + '":[{"deep":0,"deep":1}],' + body.ciphertext[1:]
            storage.safe_append_event(db, env, replace(body, ciphertext=raw), '2')
            storage.materialize_pending(db, T2, '2')
    before = path.read_bytes()
    result = audit(path, projector_version='4')
    assert result == audit(path, projector_version='4')
    assert result['errors'] == []
    assert [(r['event_id'], r['schema_version'], r['path'], r['key']) for r in result['findings']] == [
        (eid, '0', path, key)
        for eid, outer in [('e-1','text'), ('e-2','claims'), ('e-3','claims')]
        for path, key in [([outer, 0], 'deep'), ([], outer)]]
    assert path.read_bytes() == before


@pytest.mark.parametrize('value,reason', [(None,'unavailable'), ('{','invalid_json')])
def test_bad_payload_is_never_a_clean_scan(tmp_path, value, reason):
    from nyx.payload_audit import audit
    path = tmp_path / 'db'
    with closing(storage.init_db(path, create=True, indexed_projectors=set())) as db:
        storage.safe_append_event(db, *entries('2')[0], '2')
        with db:
            db.execute('UPDATE payloads SET ciphertext=?', (value,))
    before = path.read_bytes()
    assert audit(path, projector_version='4')['errors'] == [
        {'event_id':'e-1', 'schema_version':'0', 'reason':reason}]
    assert path.read_bytes() == before
