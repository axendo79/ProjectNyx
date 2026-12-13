"""NEW from ADR 0036 S1–S5, T2/T3/T4/T6. Raw admission prerequisites."""
from dataclasses import replace
import json

import pytest

from nyx import events, hashing, ingestion, integrity, storage, writer
from nyx.strict_payload import DuplicatePayloadKey
from test_event_integrity import entries, rehash


def request():
    return writer.prepare_event(event_type=events.ENTITY_MENTION_RECORDED,
        origin_type='observed', source={'actor_id': 'test'}, source_class='synthetic',
        occurred_at='2026-10-15T00:00:00Z', payload={'field': 1}, event_id='event')


@pytest.mark.parametrize('version', ['0', '1', '2', '3'])
def test_strict_never_enters_frozen_decoder(monkeypatch, version):
    env, payload = entries('2')[0]
    strict = rehash(env, schema_version='1')
    semantic, body = request()
    semantic = replace(semantic, schema_version='1')
    def forbidden(*args, **kwargs):
        pytest.fail('old decoder consulted')
    monkeypatch.setattr(integrity, 'decode_payload', forbidden)
    monkeypatch.setattr(writer, 'validate_request', forbidden)
    for call in (
        lambda: storage.safe_append_event(object(), strict, payload, version),
        lambda: storage.append_submission(object(), (semantic, body), version),
        lambda: ingestion.submit(object(), (semantic, body), object(), version),
    ):
        with pytest.raises(integrity.IntegrityError, match='schema_version'):
            call()


@pytest.mark.parametrize('raw', ['{"x":0,"x":1}', '{"claims":[{"a":1},{"v":{"k":1,"k":2}}]}'])
def test_duplicate_refusal_before_storage_or_publication(raw):
    env, payload = entries('2')[0]
    strict = rehash(env, schema_version='1')
    semantic, body = request()
    pair = replace(semantic, schema_version='1'), replace(body, ciphertext=raw)
    for call in (
        lambda: storage.safe_append_event(object(), strict, replace(payload, ciphertext=raw), '4'),
        lambda: storage.append_submission(object(), pair, '4'),
        lambda: ingestion.submit(object(), pair, object(), '4'),
    ):
        with pytest.raises(DuplicatePayloadKey):
            call()


def test_strict_pair_validates_raw_before_hash_and_retains_text():
    env, payload = entries('2')[0]
    strict = rehash(env, schema_version='1')
    decoded = json.loads(payload.ciphertext)
    text = json.dumps(decoded, indent=2)
    other = replace(payload, ciphertext=text)
    assert integrity.decode_recorded(strict, other, projector_version='4') == decoded
    assert other.ciphertext == text
    assert strict.payload_hash == hashing._sha256_hex(hashing.canonical_json(decoded))
    with pytest.raises(integrity.IntegrityError, match='payload hash mismatch'):
        integrity.decode_recorded(strict, replace(other, ciphertext='{}'), projector_version='4')
    key = json.dumps(next(iter(decoded)))
    duplicate = replace(other, ciphertext='{' + key + ':null,' + text[1:])
    assert integrity.decode_recorded(env, duplicate, projector_version='4') == decoded
    with pytest.raises(DuplicatePayloadKey):
        integrity.decode_recorded(strict, duplicate, projector_version='4')
    with pytest.raises(integrity.IntegrityError, match='schema_version'):
        integrity.decode_payload(strict, other)


def test_strict_preparation_retains_noncanonical_text_and_hash():
    semantic, _ = request()
    text = ' { "field" : 1 } '
    pair = writer.prepare_strict_event(projector_version='4', event_type=semantic.event_type,
        origin_type='observed', source={'actor_id': 'test'}, source_class='synthetic',
        occurred_at=semantic.occurred_at, payload=text, event_id='event')
    assert pair[0].schema_version == '1'
    assert pair[1].ciphertext == text
    env, payload = writer.assign_strict(pair, semantic.occurred_at, None, projector_version='4')
    assert payload.ciphertext == text
    assert integrity.decode_recorded(env, payload, projector_version='4') == {'field': 1}


def test_preparation_checks_raw_and_final_mapping_serialization_before_allocation(monkeypatch):
    def forbidden():
        pytest.fail('unexpected allocation')
    monkeypatch.setattr(writer, 'new_event_id', forbidden)
    kwargs = dict(event_type=events.OBSERVATION_RECORDED, origin_type='observed',
                  source={'actor_id': 'test'}, source_class='synthetic',
                  occurred_at='2026-10-15T00:00:00Z')
    with pytest.raises(TypeError, match='projector_version'):
        writer.prepare_strict_event(payload={}, **kwargs)
    with pytest.raises(ValueError):
        writer.prepare_strict_event(projector_version='3', payload={}, **kwargs)
    raw = '{"claims":[{"x":1},{"x":0,"x":1}]}'
    with pytest.raises(DuplicatePayloadKey):
        writer.prepare_strict_event(projector_version='4', payload=raw, **kwargs)
    monkeypatch.setattr(hashing, 'canonical_json', lambda data: raw)
    with pytest.raises(DuplicatePayloadKey):
        writer.prepare_strict_event(projector_version='4', payload={}, **kwargs)


def test_exact_old_retrieval_and_conflicts_without_publication(tmp_path):
    from contextlib import closing
    from nyx import ingestion

    with closing(storage.init_db(tmp_path / 'synthetic.db', create=True, indexed_projectors=set())) as db:
        old = ingestion.prepare_mention(db, mention_id='m', subject_id='s', text='text',
            source={'actor_id': 'test'}, source_class='synthetic', occurred_at='2026-07-13T11:00:00Z',
            origin_type='observed', event_id='event')
        raw = '{"text":"first",' + old[1].ciphertext[1:]
        old = old[0], replace(old[1], ciphertext=raw)
        recorded = storage.append_submission(db, old, '3')
        before = tuple(db.iterdump())
        assert storage.retrieve_submission(db, old, projector_version='4') == recorded
        for change in ((old[0], replace(old[1], ciphertext=raw + ' ')),
                       (replace(old[0], source='{"actor_id":"test","config":{}}'), old[1])):
            with pytest.raises(integrity.IntegrityError, match='semantic contents'):
                storage.retrieve_submission(db, change, projector_version='4')
        with pytest.raises(DuplicatePayloadKey):
            storage.retrieve_submission(db, (replace(old[0], schema_version='1'), old[1]),
                                        projector_version='4')
        assert tuple(db.iterdump()) == before
        assert not db.in_transaction
