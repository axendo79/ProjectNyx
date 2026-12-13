"""NEW ADR 0036 T5/T10. Independent raw audit over public synthetic pairs."""
from contextlib import closing

from nyx import integrity, raw_projection, storage, strict_payload
from scripts.verify_store import verify_store
from test_forward_expiry import canonical_order_log
from test_reducer_boundary import T2
from test_strict_writer import strict_request


def test_strict_verifier_independent_and_detects_duplicate(tmp_path, monkeypatch):
    path = tmp_path / 'db'
    with closing(storage.init_db(path, create=True, indexed_projectors=set())) as conn:
        for pair in canonical_order_log(canonical=True):
            storage.append_submission(conn, strict_request(pair), '4')
            storage.materialize_pending(conn, T2, '4')
        def forbidden(*args, **kwargs):
            raise AssertionError('production path invoked by verifier')
        for module, name in [(strict_payload, 'check_keys'), (integrity, 'decode_recorded'),
                             (raw_projection, '_delta'), (storage, '_read_snapshot')]:
            monkeypatch.setattr(module, name, forbidden)
        result = verify_store(path, '4')
        assert result['ok'] and result['checked']['lineage'] > 0, result['failures']
        with conn:
            text, = conn.execute("SELECT ciphertext FROM payloads WHERE event_id='e-1'").fetchone()
            damaged = '{"text":"discarded",' + text.lstrip()[1:]
            conn.execute("UPDATE payloads SET ciphertext=? WHERE event_id='e-1'", (damaged,))
        result = verify_store(path, '4')
        assert not result['ok']
        assert any('duplicate_payload_key' in f['message'] for f in result['failures'])
