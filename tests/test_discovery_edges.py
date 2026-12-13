"""NEW from ADR 0037 O2–O10 and independent Assignment 001 review."""
from contextlib import closing
import sqlite3

import pytest

from nyx import discovery as api, discovery_index, events, ingestion, storage
from scripts.verify_store import verify_discovery
from test_reducer_boundary import T2, claim, event, mention
from test_strict_writer import strict_request


def corpus():
    log = []
    for sid, mid, text in [('s1','z','😀%_é'), ('s2','a','😀%_é'), ('only','m','😀%_e\u0301')]:
        data = mention(sid, mid) | {'text': text}
        log.append(event(events.ENTITY_MENTION_RECORDED, data, len(log)+1, log[-1] if log else None))
    for sid, mid, prop in [('s2','a','A'), ('s1','z','A'), ('s2','a','B'), ('s1','z','C')]:
        name = sid + prop
        data = {'claims': [claim('c'+name, 'b'+name, sid, mid, prop)]}
        log.append(event(events.OBSERVATION_RECORDED, data, len(log)+1, log[-1]))
    return log


@pytest.fixture(params=['2','3','4'])
def publication(tmp_path, request):
    path = tmp_path / 'original'
    v = request.param
    with closing(storage.init_db(path, create=True, indexed_projectors={v})) as db:
        discovery_index.reconcile(db, as_of=T2)
        for pair in corpus():
            storage.safe_append_event(db, *pair, '2')
            storage.materialize_pending(db, T2, '2')
            if v != '2':
                storage.materialize_pending(db, T2, v)
        with closing(storage.open_readonly(path)) as reader:
            yield db, reader, v


def pages(operation, reader, **args):
    page = operation(reader, page_size=1, **args)
    items = []
    while True:
        assert page['status'] == 'ok' and len(items) < 10
        items.extend(page['items'])
        if page['end']:
            return items
        page = operation(reader, page_size=1, cursor=page['next_cursor'], **args)


def test_discovery_order_literal_scope_and_distinctness(publication):
    db, reader, v = publication
    options = dict(projector_version=v)
    assert [i['subject_id'] for i in pages(api.list_subjects, reader, **options)] == ['only','s1','s2']
    for subject, expected in [(None, 'ABC'), ('s1', 'AC'), ('s2', 'AB'), ('only', '')]:
        rows = pages(api.list_properties, reader, subject_id=subject, **options)
        assert [r['property_id'] for r in rows] == list(expected)
    for text, mode, ids in [('😀%_', 'prefix', 'maz'), ('😀%_é','exact','az'),
                            ('😀%_e\u0301','exact','m'), ('😀%x','prefix','')]:
        rows = pages(api.find_mention, reader, mode=mode, text=text, **options)
        assert [r['mention_id'] for r in rows] == list(ids)


def test_continuation_after_rebuild_and_copy(publication, tmp_path):
    db, reader, v = publication
    options = dict(projector_version=v, page_size=1)
    token = api.list_mentions(reader, **options)['next_cursor']
    second = api.list_mentions(reader, cursor=token, **options)
    storage.rebuild_projection(db, T2, v)
    assert api.list_mentions(reader, cursor=token, **options) == second
    path = tmp_path / 'copy'
    with closing(sqlite3.connect(path)) as copy:
        reader.backup(copy)
    with closing(storage.open_readonly(path)) as copy:
        assert api.list_mentions(copy, cursor=token, **options) == second
    assert verify_discovery(path, projector_version=v)['ok']


def test_invalid_descriptor_before_unavailable_index(publication):
    db, reader, v = publication
    options = dict(projector_version=v, page_size=1)
    token = api.list_mentions(reader, **options)['next_cursor']
    parsed = api._decode(token)
    del parsed['query']['mode']
    with db:
        db.execute('DELETE FROM o3_builds')
    assert api.list_mentions(reader, cursor=token, **options)['status'] == 'unavailable'
    assert api.list_mentions(reader, cursor=api._encode(parsed), **options)['status'] == 'invalid_cursor'


@pytest.mark.parametrize('damage', [
    "UPDATE o3_beliefs SET property_id='Y',property_key=x'59' WHERE property_id='C'",
    "DELETE FROM o3_subjects WHERE subject_id='s1'",
    "DROP INDEX idx_o3_mentions_text",
])
def test_visible_corruption_is_not_a_successful_page(publication, damage):
    db, reader, v = publication
    with db:
        db.execute(damage)
    if damage.startswith('DROP'):
        page = api.find_mention(reader, projector_version=v, text='😀', mode='prefix')
    else:
        page = api.list_properties(reader, projector_version=v)
    assert page['status'] == 'unavailable' and 'items' not in page


def test_mixed_restart_retains_old_views_and_precedes_continuation(tmp_path):
    path = tmp_path / 'mixed'
    desired = {'2', '3', '4'}
    log = corpus()
    with closing(storage.init_db(path, create=True, indexed_projectors=desired, clock=lambda:T2)) as db:
        discovery_index.reconcile(db, as_of=T2)
        for pair in log[:2]:
            storage.safe_append_event(db, *pair, '2')
            for v in desired:
                storage.materialize_pending(db, T2, v)
        before = db.execute("SELECT * FROM o3_builds WHERE projector_version!='4' ORDER BY 1").fetchall()
        with closing(storage.open_readonly(path)) as reader:
            options = dict(projector_version='2', page_size=1)
            cursor = api.list_mentions(reader, **options)['next_cursor']
            ingestion.submit(db, strict_request(log[2]), T2, '4')
            assert api.list_mentions(reader, cursor=cursor, **options) == {
                'status': 'unavailable', 'reason': 'unsupported_log_profile'}
    with closing(storage.init_db(path, indexed_projectors=desired, clock=lambda:T2)) as db:
        discovery_index.reconcile(db, as_of=T2)
        ingestion.submit(db, strict_request(log[3]), T2, '4')
        assert db.execute("SELECT * FROM o3_builds WHERE projector_version!='4' ORDER BY 1").fetchall() == before
    assert verify_discovery(path, projector_version='4')['ok']


@pytest.mark.parametrize('v', ['3', '4'])
@pytest.mark.parametrize('kind', [events.CORRECTION_APPENDED, events.CANDIDATE_REPLACED, events.CANDIDATE_EXPIRED])
def test_transition_traversal_replay_and_unchanged_associations(tmp_path, v, kind):
    from test_forward_correction import correction, initial_log
    from test_forward_expiry import expiry
    from test_forward_replacement import replacement

    path = tmp_path / 'transition'
    log = initial_log()
    data = {events.CORRECTION_APPENDED: correction, events.CANDIDATE_REPLACED: replacement,
            events.CANDIDATE_EXPIRED: expiry}[kind](['c-A'])
    log.append(event(kind, data, 3, log[-1]))
    with closing(storage.init_db(path, create=True, indexed_projectors={v}, clock=lambda:T2)) as db:
        discovery_index.reconcile(db, as_of=T2)
        for position, pair in enumerate(log, 1):
            if position == 3:
                for table in ('o3_beliefs', 'o3_subjects', 'o3_mentions'):
                    for action in ('INSERT', 'DELETE', 'UPDATE'):
                        db.execute(f"""CREATE TEMP TRIGGER forbid_{table}_{action} BEFORE {action} ON {table}
                                       BEGIN SELECT RAISE(ABORT, 'unrelated association write'); END""")
            if v == '4':
                ingestion.submit(db, strict_request(pair), T2, v)
            else:
                storage.safe_append_event(db, *pair, v)
                storage.materialize_pending(db, T2, v)
            audit = verify_discovery(path, projector_version=v)
            assert audit['ok'], audit['failures']
            with closing(storage.open_readonly(path)) as reader:
                raw = storage.read_raw_events(reader, projector_version='4')
                for operation in ('list_subjects','list_mentions','list_properties','list_beliefs'):
                    page = getattr(api, operation)(reader, projector_version=v)
                    replay = api.replay_discovery(raw, as_of=T2, projector_version=v, query={'operation':operation})
                    assert page['prefix'] == replay['prefix']
                    assert [dict(item, handle=None) for item in page['items']] == [
                        dict(item, handle=None) for item in replay['items']]
                if position == 3:
                    details = api.read_details(reader, projector_version=v, handle=page['items'][0]['handle'])
                    assert len(details['live']) == (2 if kind == events.CANDIDATE_EXPIRED else 3)
                    ended, = details['retained']
                    assert ended['candidate']['claim_candidate_id'] == 'c-A'
                    assert ended['ending_relation']['event_id'] == pair[0].event_id
                    with pytest.raises(ValueError, match="multiple ClaimCandidates"):
                        storage.read_belief_scalar(reader, 'b-a', v)


def test_frozen_two_prefix_can_serve_stale_before_transition(tmp_path):
    from test_forward_correction import append, initial_log, correction

    path = tmp_path / 'transition'
    log = initial_log()
    with closing(storage.init_db(path, create=True, indexed_projectors={'2', '3'})) as db:
        discovery_index.reconcile(db, as_of=T2)
        for pair in log:
            append(db, pair)
            storage.materialize_pending(db, T2, '2')
        append(db, event(events.CORRECTION_APPENDED, correction(['c-A']), 3, log[-1]))
        before = tuple(db.iterdump())
        with pytest.raises(NotImplementedError):
            storage.rebuild_projection(db, T2, '2')
        assert tuple(db.iterdump()) == before
        with closing(storage.open_readonly(path)) as reader:
            page = api.list_beliefs(reader, projector_version='2')
            assert page['status'] == 'ok' and page['stale']
            assert (page['prefix']['log_position'], page['tip']['log_position']) == (2, 3)


def test_copied_report_history_discoverable_with_frozen_report_guards(tmp_path):
    from nyx import raw_projection, report_importer, reports
    from test_report_admission import AS_OF, deployment
    from test_report_importer import PATH, REVISION
    from test_report_policy import REPOSITORY

    owner = deployment(tmp_path)
    with closing(owner.open_writer(create=True, indexed_projectors=set())) as db:
        report_importer.prepare_import(db, REPOSITORY, REVISION, [PATH], 'public', projector_version='2')
        result = report_importer.resume_import(db, 'public', projector_version='2')
        ids = result['claim_candidate_ids']
        raw = storage.read_raw_events(db, projector_version='4')
        raw_projection.prove_adoption(raw, as_of=AS_OF, projector_version='4')
    with closing(owner.open_writer(indexed_projectors={'2','3','4'})) as db:
        discovery_index.reconcile(db, as_of=AS_OF)
        with closing(storage.open_readonly(owner.store)) as reader:
            baseline = reports.read_report_details(reader, ids, projector_version='2')
            assert len(baseline['reports']) == 3
            for v in ('2','3','4'):
                audit = verify_discovery(owner.store, projector_version=v)
                assert audit['ok'], audit['failures']
                item, = api.list_mentions(reader, projector_version=v)['items']
                hit, = api.find_mention(reader, projector_version=v, mode='exact', text=item['text'])['items']
                seen = set()
                for row in api.list_beliefs(reader, projector_version=v, subject_id=hit['subject_id'])['items']:
                    details = api.read_details(reader, projector_version=v, handle=row['handle'])
                    seen.update(c['claim_candidate_id'] for c in details['live'])
                assert seen == set(ids)
                if v != '2':
                    with pytest.raises(ValueError, match='explicit projector'):
                        reports.read_report_details(reader, ids, projector_version=v)
