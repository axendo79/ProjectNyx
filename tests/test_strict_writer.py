"""NEW from ADR 0036 S3/S5/V2–V5/T3–T5/T9. No external stores."""
from contextlib import closing
from dataclasses import replace
import json

import pytest

from nyx import discovery_index, ingestion, integrity, raw_projection, storage, writer
from nyx.strict_payload import DuplicatePayloadKey
from test_event_integrity import entries
from test_reducer_boundary import T2


def strict_request(pair):
    env, body = pair
    return writer.prepare_strict_event(projector_version='4', event_type=env.event_type,
        origin_type=env.origin_type, source=json.loads(env.source), source_class=env.source_class,
        occurred_at=env.occurred_at, payload=' '+body.ciphertext, event_id=env.event_id,
        entity_refs=None if env.entity_refs is None else json.loads(env.entity_refs))


@pytest.mark.parametrize('desired', [set(), {'4'}])
def test_strict_pending_retry_recovery_and_named_reads(tmp_path, desired):
    with closing(storage.init_db(tmp_path / 'db', create=True, indexed_projectors=desired)) as db:
        discovery_index.reconcile(db, as_of=T2)
        raw = []
        for old in entries('2'):
            request = strict_request(old)
            recorded = storage.append_submission(db, request, '4')
            assert recorded[0].schema_version == '1'
            assert recorded[1].ciphertext == request[1].ciphertext
            raw.append(recorded)
            before = tuple(db.iterdump())
            assert ingestion.submit(db, request, T2, '4') == recorded
            assert not storage.safe_append_event(db, *recorded, '4')
            with pytest.raises(DuplicatePayloadKey):
                ingestion.submit(db, (request[0], replace(request[1], ciphertext='{"a":1,"a":1}')), T2, '4')
            assert tuple(db.iterdump()) == before
            assert storage.materialize_pending(db, T2, '4') == 1
            snapshot = raw_projection.project_snapshot(raw, as_of=T2, projector_version='4')
            assert storage.read_snapshot(db, '4').complete() == snapshot.complete()
            if desired:
                assert discovery_index.membership(snapshot, projector_version='4')['mentions'] == db.execute(
                    'SELECT * FROM o3_mentions').fetchall()
        assert storage.read_candidate_sets(db, 'b-a', '4') == snapshot.candidate_sets('b-a')
        assert storage.rebuild_projection(db, T2, '4') == snapshot.beliefs()
        assert storage.evaluate_whole_view(db, T2, '4') == snapshot.beliefs()
        with pytest.raises(integrity.IntegrityError):
            storage.read_all_events(db)


def test_old_prefix_then_strict_preserves_frozen_rows(tmp_path):
    with closing(storage.init_db(tmp_path / 'db', create=True, indexed_projectors={'3','4'})) as db:
        discovery_index.reconcile(db, as_of=T2)
        log = entries('2')
        storage.safe_append_event(db, *log[0], '3')
        storage.materialize_pending(db, T2, '3')
        frozen = storage.read_snapshot(db, '3').complete()
        storage.materialize_pending(db, T2, '4')
        assert not storage.safe_append_event(db, *log[0], '4')
        with pytest.raises(integrity.IntegrityError):
            storage.safe_append_event(db, *log[1], '4')
        pair = ingestion.submit(db, strict_request(log[1]), T2, '4')
        assert storage.read_snapshot(db, '3').complete() == frozen
        with db:
            db.execute('BEGIN')
            with pytest.raises(discovery_index.Unavailable, match='unsupported_log_profile'):
                discovery_index.anchor(db, projector_version='3')
        assert storage.read_snapshot(db, '4').event_id == pair[0].event_id
