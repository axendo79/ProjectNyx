"""NEW ADR 0036 S1, S3, S5 and V6. Public selector and transaction boundaries."""
from contextlib import closing
from dataclasses import replace
import json

import pytest

from nyx import ingestion, skeleton, storage, writer
from nyx.strict_payload import DuplicatePayloadKey
from schema_fixtures import historical_store
from test_joint_ownership import mention
from test_reducer_boundary import T2, claim
from test_strict_writer import strict_request
from test_event_integrity import entries


@pytest.mark.parametrize('method', [skeleton.record_mention, skeleton.record_observation])
def test_path_wrapper_never_opens_for_strict_duplicate(tmp_path, monkeypatch, method):
    pair = strict_request(entries('2')[0])
    bad = pair[0], replace(pair[1], ciphertext='{"x":0,"x":1}')
    def forbidden(*args, **kwargs):
        pytest.fail('wrapper reached storage before raw preflight')
    monkeypatch.setattr(storage, 'init_db', forbidden)
    with pytest.raises(DuplicatePayloadKey):
        method(tmp_path / 'store', bad, projector_version='4')
    assert not list(tmp_path.iterdir())


@pytest.mark.parametrize('version', [4, 5])
def test_old_store_refuses_strict_retrieval(tmp_path, version):
    path = tmp_path / 'legacy'
    with closing(historical_store(path, version)) as db:
        request = mention(db)
        storage.append_submission(db, request, '2')
    before = path.read_bytes()
    with closing(storage.open_readonly(path)) as reader:
        with pytest.raises(storage.SchemaCompatibilityError, match='schema 6'):
            storage.retrieve_submission(reader, request, projector_version='4')
        assert not reader.in_transaction
    assert path.read_bytes() == before


def test_observation_mapping_selects_strict_profile_before_allocating(tmp_path, monkeypatch):
    with closing(storage.init_db(tmp_path / 'db', create=True, indexed_projectors=set(), clock=lambda:T2)) as db:
        pair = entries('2')[0]
        ingestion.submit(db, strict_request(pair), T2, '4')
        args = dict(claims=[claim()], source=json.loads(pair[0].source), source_class=pair[0].source_class,
                    occurred_at=pair[0].occurred_at, projector_version='4')
        request = ingestion.prepare_observation(db, **args)
        assert request[0].schema_version == '1'
        def forbidden():
            pytest.fail('allocated ID before checking serialized mapping')
        monkeypatch.setattr(writer, 'new_event_id', forbidden)
        monkeypatch.setattr(writer.hashing, 'canonical_json', lambda value: '{"a":1,"a":2}')
        with pytest.raises(DuplicatePayloadKey):
            ingestion.prepare_observation(db, **args)


def test_original_text_rechecked_under_append_lock(tmp_path):
    with closing(storage.init_db(tmp_path / 'db', create=True, indexed_projectors=set())) as db:
        request = strict_request(entries('2')[0])
        before = tuple(db.iterdump())
        def swap(sql):
            if sql == 'BEGIN IMMEDIATE':
                object.__setattr__(request[1], 'ciphertext', '{"x":0,"x":1}')
        db.set_trace_callback(swap)
        with pytest.raises(DuplicatePayloadKey):
            storage.append_submission(db, request, '4')
        db.set_trace_callback(None)
        assert tuple(db.iterdump()) == before


def test_duplicate_on_disk_blocks_all_strict_consumers_and_leaves_prior_prefix(tmp_path):
    from nyx import discovery_index, raw_projection

    path = tmp_path / 'db'
    with closing(storage.init_db(path, create=True, indexed_projectors={'4'}, clock=lambda:T2)) as db:
        discovery_index.reconcile(db, as_of=T2)
        request = strict_request(entries('2')[0])
        env, body = storage.append_submission(db, request, '4')
        damaged = replace(body, ciphertext='{"text":"discarded",' + body.ciphertext.lstrip()[1:])
        assert json.loads(damaged.ciphertext) == json.loads(body.ciphertext)
        with db:
            db.execute('UPDATE payloads SET ciphertext=?', (damaged.ciphertext,))
        before = tuple(db.iterdump())
        for operation in (
            lambda: storage.retrieve_submission(db, request, projector_version='4'),
            lambda: storage.safe_append_event(db, env, damaged, '4'),
            lambda: storage.read_raw_events(db, projector_version='4'),
            lambda: raw_projection.project_snapshot([(env, damaged)], as_of=T2, projector_version='4'),
            lambda: storage.materialize_pending(db, T2, '4'),
            lambda: storage.rebuild_projection(db, T2, '4'),
            lambda: discovery_index.reconcile(db, as_of=T2),
        ):
            with pytest.raises(DuplicatePayloadKey):
                operation()
            assert not db.in_transaction and tuple(db.iterdump()) == before


def test_invalid_input_cannot_publish_unrelated_pending_pair(tmp_path):
    from nyx import discovery_index
    with closing(storage.init_db(tmp_path / 'db', create=True, indexed_projectors={'4'}, clock=lambda:T2)) as db:
        discovery_index.reconcile(db, as_of=T2)
        first, second, _ = map(strict_request, entries('2'))
        storage.append_submission(db, first, '4')
        before = tuple(db.iterdump())
        malformed = second[0], replace(second[1], ciphertext='{"claims":[{"a":1,"a":1}]}')
        with pytest.raises(DuplicatePayloadKey):
            ingestion.submit(db, malformed, T2, '4')
        assert tuple(db.iterdump()) == before
        assert db.execute("SELECT log_position FROM o3_builds").fetchone() == (0,)
