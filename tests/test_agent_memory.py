"""Offline protocol, evidence and recovery checks. Every store is disposable."""
from contextlib import closing
import json
import sqlite3
import subprocess
import sys

import pytest

from nyx import integrity, storage, strict_payload
from scripts import agent_demo as demo, agent_memory as agent

QUERY = dict(text='North', mode='prefix', property_id='temperature-C', scope='live',
             max_items=20, max_bytes=10000)


def rows(result):
    return [json.loads(row) for row in result['context'].split('\n') if row]


def fingerprint(path):
    with closing(sqlite3.connect((path / agent.DB).as_uri() + '?mode=ro', uri=True)) as db:
        return tuple(db.iterdump())


@pytest.fixture(params=['3', '4'])
def lab(request, tmp_path):
    root = tmp_path / 'fixture'
    owner = agent.identity('observer', request.param)
    agent.administer(root, owner, 'init')
    with closing(agent.Service(root, owner, 'day', writable=True)) as api:
        yield api


def submit(api, *names):
    entries = demo.submissions()
    return [api.handle(agent.encode(entries[name])) for name in names]


def test_genesis_identity_and_read_boundary(lab):
    assert lab.read('sessions')['sessions'] == {}
    empty = lab.read('recall', **QUERY)
    assert empty['complete'] and empty['position'] == empty['tip'] == 0
    submit(lab, 'label')
    mention = lab.read('recall', **QUERY)
    assert mention['mentions'] == 1 and mention['beliefs'] == 0
    lab.close()
    before = fingerprint(lab.root)
    for owner in (dict(lab.owner, agent='wrong'),
                  dict(lab.owner, projector_version='3' if lab.owner['projector_version'] == '4' else '4')):
        with pytest.raises(agent.Unavailable):
            agent.administer(lab.root, owner, 'recover')
    with closing(agent.Service(lab.root, lab.owner, 'visitor')) as visitor:
        with pytest.raises(ValueError):
            submit(visitor, 'reading')
        assert visitor.read('sessions')['sessions'] == {'day': ['label']}
    assert fingerprint(lab.root) == before


def test_budget_disagreement_and_tied_cutoff(lab):
    first = submit(lab, 'label', 'reading', 'other')
    before = fingerprint(lab.root)
    full = lab.read('recall', **QUERY)
    assert [r['value'] for r in rows(full)] == ['31', '14']
    assert full['live'] == 2 and full['complete']
    assert full['utf8_bytes'] == len(full['context'].encode())
    for budget, count in ((full['utf8_bytes'], 2), (full['utf8_bytes'] - 1, 1), (0, 0)):
        result = lab.read('recall', **dict(QUERY, max_bytes=budget))
        assert result['returned'] == count and result['omitted'] == 2 - count
        assert result['complete'] is (count == 2)
    for order in ('preferred', 'recent'):
        request = dict(QUERY, order=order, max_items=1)
        if order == 'preferred':
            request['prefer'] = ['second']
        selected = lab.read('recall', **request)
        assert rows(selected)[0]['candidate_id'] == 'second'
        assert selected['truncated'] and not selected['complete']
        with pytest.raises(ValueError, match='abstain'):
            demo.chat_request(dict(status='ok', **selected), model='mock', protocol='ollama', question='Q')
    assert fingerprint(lab.root) == before
    # The writer fixture intentionally ties every recording instant.
    tied = first[0]['committed']['recorded_at']
    assert lab.read('recall', as_of=tied, **QUERY)['context'] == full['context']
    assert lab.read('recall', as_of='2026-01-01T00:00:00Z', **QUERY)['position'] == 0
    for n in (-1, 1.5, True):
        with pytest.raises(ValueError):
            lab.read('recall', **dict(QUERY, max_items=n))


def test_trace_does_not_change_candidate_or_establish_falsity(lab):
    submit(lab, 'label', 'reading', 'other', 'fix')
    original = fingerprint(lab.root)
    edges = {'revised': ['first', 'second'], 'second': ['revised']}
    trace = lab.read('trace', dependencies=edges)
    assert trace['review_paths']['second'] == ['first', 'revised', 'second']
    assert trace['evidence']['first']['ending_relation']['event_id'] == 'fix'
    for signal in ['withdrawn', 'weakened']:
        review = lab.read('trace', dependencies={'second': ['revised']}, signals={'revised': signal})
        assert review['review_paths']['second'] == ['revised', 'second']
        assert 'undetermined' in review['interpretation']
        assert review['evidence']['second']['candidate']['live_status'] == 'live'
    missing = lab.read('trace', dependencies={'second': ['unknown']})
    assert missing['missing'] == ['unknown'] and not missing['complete']
    assert lab.read('candidate', candidate_id='revised')['detail']['candidate']['verification_state'] == 'verified'
    assert fingerprint(lab.root) == original


def test_committed_but_unpublished_retry_and_recovery(lab, monkeypatch):
    submit(lab, 'label', 'reading')
    with monkeypatch.context() as patch:
        def crash(*args):
            raise RuntimeError('interrupted')
        patch.setattr(storage, 'materialize_pending', crash)
        with pytest.raises(RuntimeError, match='interrupted'):
            submit(lab, 'fix')
    before = fingerprint(lab.root)
    result = lab.read('recall', **QUERY)
    assert result['stale'] and not result['complete'] and result['position'] == 2 and result['tip'] == 3
    assert rows(result)[0]['value'] == '31'
    pending, = submit(lab, 'fix')
    assert pending['retry'] and pending['publication']['stale']
    at = pending['committed']['recorded_at']
    historical = lab.read('recall', as_of=at, **QUERY)
    assert historical['position'] == 3 and rows(historical)[0]['value'] == '13'
    lab.close()
    with closing(agent.Service(lab.root, lab.owner, 'different', writable=True)) as wrong:
        with pytest.raises(integrity.IntegrityError):
            submit(wrong, 'fix')
    assert fingerprint(lab.root) == before
    backup, restored = lab.root.parent / 'archive', lab.root.parent / 'recovered'
    agent.administer(lab.root, lab.owner, 'backup', backup)
    agent.administer(backup, lab.owner, 'restore', restored)
    assert agent.administer(restored, lab.owner, 'recover')['audit']['event_count'] == 3
    with closing(agent.Service(restored, lab.owner, 'read')) as reader:
        assert reader.read('recall', **QUERY)['context'] == historical['context']
    assert fingerprint(lab.root) == before


def test_strict_text_keeps_original_identity_and_refuses_duplicates(tmp_path):
    owner = agent.identity('observer', '4')
    root = tmp_path / 'synthetic'
    agent.administer(root, owner, 'init')
    with closing(agent.Service(root, owner, 'morning', writable=True)) as service:
        request = demo.submissions()['label']
        bad = dict(request, payload='{"mention_id":"x","mention_id":"y"}')
        with pytest.raises(strict_payload.DuplicatePayloadKey):
            service.handle(agent.encode(bad))
        assert service.db is None
        payload = '  ' + json.dumps(request['payload'], indent=1)
        request['payload'] = payload
        result = service.handle(agent.encode(request))
        assert result['payload']['ciphertext'] == payload and result['committed']['schema_version'] == '1'
        assert service.handle(agent.encode(request))['retry']
        with pytest.raises(integrity.IntegrityError):
            service.handle(agent.encode(dict(request, payload=payload.strip())))
        assert service.read('event', event_id='label')['payload']['ciphertext'] == payload


def test_full_audit_catches_filtered_omission_and_explicit_recovery(lab):
    submit(lab, 'label', 'reading')
    lab.close()
    with closing(sqlite3.connect(lab.root / agent.DB)) as db, db:
        db.execute('DELETE FROM o3_mentions')
    before = fingerprint(lab.root)
    with pytest.raises(agent.Unavailable):
        lab.read('recall', **QUERY)
    with pytest.raises(agent.Unavailable):
        agent.administer(lab.root, lab.owner, 'backup', lab.root.parent / 'bad')
    assert not (lab.root.parent / 'bad').exists()
    assert fingerprint(lab.root) == before
    assert agent.administer(lab.root, lab.owner, 'recover')['audit']['ok']
    assert lab.read('recall', **QUERY)['live'] == 1


def test_batch_pins_one_audited_snapshot_and_releases_it(lab, monkeypatch):
    submit(lab, 'label', 'reading')
    real = agent.discovery.read_details
    calls = []

    def advance(db, **kwargs):
        calls.append(db)
        if len(calls) == 1:
            submit(lab, 'other')
        return real(db, **kwargs)

    monkeypatch.setattr(agent.discovery, 'read_details', advance)
    result = lab.read('batch', queries=[QUERY, dict(QUERY, order='recent')])
    assert result['complete'] and result['tip'] == 2
    assert [r['live'] for r in result['items']] == [1, 1] and len(calls) == 1
    assert lab.read('recall', **QUERY)['live'] == 2 and len(calls) == 2
    with pytest.raises(sqlite3.ProgrammingError):
        calls[0].execute('SELECT 1')


@pytest.mark.parametrize('projector_version', ['3', '4'])
def test_process_restart_archive_and_mock_agent(tmp_path, projector_version):
    report = demo.demonstrate(tmp_path, projector_version)
    assert report['audit']['ok'] and report['audit']['event_count'] == 5
    assert report['restored_equal'] and report['historical']['position'] == 3
    assert report['history']['retained'] == 2 and report['history']['live'] == 1
    assert report['sessions']['sessions']['evening'] == ['fix', 'expire']
    assert rows(report['current'])[0]['support'][0]['session'] == 'evening'
    assert report['correction']['envelope']['event_type'] == 'correction_appended'
    for transport in report['mocks'].values():
        assert transport['request']['stream'] is False and '[fix]' in transport['simulated_reply']
    saved = tmp_path / 'archive'
    (saved / 'sha256').write_bytes(b'0' * 64)
    with pytest.raises(agent.Unavailable):
        agent.administer(saved, agent.identity('observer', projector_version), 'restore', tmp_path / 'bad')
    assert not (tmp_path / 'bad').exists()


def test_invalid_lines_do_not_break_next_request(lab):
    child = subprocess.run([sys.executable, '-IB', str(demo.CLIENT), '--store', str(lab.root),
        '--agent', 'observer', '--projector-version', lab.owner['projector_version'], 'serve',
        '--session', 'visitor'], input=b'{"op":"submit","op":"sessions"}\n\xff\n{"op":"sessions"}\n',
        capture_output=True, check=True)
    replies = [json.loads(line) for line in child.stdout.splitlines()]
    assert [r['status'] for r in replies] == ['error', 'error', 'ok']
    assert replies[-1]['sessions'] == {}


def test_unknown_scope_matches_replay_and_opaque_text_is_literal(lab):
    entries = demo.submissions()
    entries['label']['payload']['text'] = ' '
    claim = entries['reading']['payload']['claims'][0]
    claim['claim_candidate_id'] = claim['property_id'] = ' '
    for eid in ['label', 'reading']:
        stamp = lab.handle(agent.encode(entries[eid]))['committed']['recorded_at']
    for cutoff in (None, stamp):
        with pytest.raises(agent.Unavailable, match='unknown_scope'):
            lab.read('recall', **QUERY, as_of=cutoff, subject_id='unknown')
        query = dict(QUERY, text=' ', mode='exact', property_id=' ')
        assert lab.read('recall', as_of=cutoff, **query)['live'] == 1
        assert lab.read('candidate', as_of=cutoff, candidate_id=' ')['detail']['candidate']['value'] == '31'


def test_raw_strict_number_must_be_representable_in_wire_json(tmp_path):
    owner = agent.identity('observer', '4')
    root = tmp_path / 'strict'
    agent.administer(root, owner, 'init')
    with closing(agent.Service(root, owner, 'test', writable=True)) as api:
        submit(api, 'label')
        request = demo.submissions()['reading']
        for token in ('1e9999', 'NaN'):
            text = json.dumps(request['payload']).replace('"31"', token)
            with pytest.raises(ValueError):
                api.handle(agent.encode(dict(request, payload=text)))
        assert api.read('sessions')['sessions'] == {'test': ['label']}
