"""One raw production pass, independent audit and full suffix integrity (ADR 0036 S6/V5)."""
from contextlib import closing
from dataclasses import replace
import json
import sqlite3

import pytest

from nyx import discovery_index, integrity, raw_projection, storage, writer
from nyx.strict_payload import DuplicatePayloadKey
from scripts import agent_demo, agent_memory as client
from test_event_integrity import entries
from test_strict_writer import strict_request

BEFORE = '2026-11-01T00:00:00+00:00'
EARLY = '2026-11-02T00:00:00+00:00'
LATE = '2026-11-03T00:00:00+00:00'


@pytest.fixture
def history(tmp_path):
    stamp = EARLY
    path = tmp_path/'source'
    with closing(storage.init_db(path,create=True,indexed_projectors={'4'},clock=lambda:stamp)) as db:
        discovery_index.reconcile(db,as_of=LATE)
        pairs = []
        for pair,stamp in zip(entries('2'),[EARLY,EARLY,LATE],strict=True):
            pairs.append(storage.append_submission(db,strict_request(pair),'4'))
            assert storage.materialize_pending(db,LATE,'4')==1
        assert [env.recorded_at for env,_ in pairs]==[EARLY,EARLY,LATE]
        yield db,pairs


def count(monkeypatch):
    seen = []
    original = integrity.decode_recorded
    def observe(envelope,payload,*,projector_version):
        seen.append((envelope.event_id,payload.ciphertext,projector_version))
        return original(envelope,payload,projector_version=projector_version)
    monkeypatch.setattr(integrity,'decode_recorded',observe)
    return seen


@pytest.mark.parametrize('cutoff,position',[(BEFORE,0),(EARLY,2),(LATE,3)])
def test_whole_view_checks_original_bytes_once_including_suffix(history,monkeypatch,cutoff,position):
    db, pairs = history
    snapshot = raw_projection.project_snapshot(pairs,as_of=cutoff,projector_version='4')
    assert snapshot.log_position==position
    seen = count(monkeypatch)
    db.execute('SAVEPOINT caller')
    before = tuple(db.iterdump())
    assert storage.evaluate_whole_view(db,cutoff,'4')==snapshot.beliefs()
    assert db.in_transaction and tuple(db.iterdump())==before
    db.execute('RELEASE caller')
    assert seen==[(env.event_id,payload.ciphertext,'4') for env,payload in pairs]


def test_full_rebuild_keeps_all_rows_and_membership(history,monkeypatch):
    db, pairs = history
    expected = raw_projection.project_snapshot(pairs,as_of=LATE,projector_version='4')
    seen = count(monkeypatch)
    assert storage.rebuild_projection(db,LATE,'4')==expected.beliefs()
    assert seen==[(env.event_id,payload.ciphertext,'4') for env,payload in pairs]
    assert discovery_index.membership(expected,projector_version='4')['mentions']==db.execute(
        'SELECT * FROM o3_mentions').fetchall()
    assert storage.read_raw_events(db,projector_version='4')==pairs


def test_independent_public_replay_checks_modified_pairs_again(history,monkeypatch):
    db, pairs = history
    seen = count(monkeypatch)
    raw = storage.read_raw_events(db,projector_version='4')
    assert raw==pairs and len(seen)==len(raw)
    env,payload = raw[-1]
    raw[-1] = env,replace(payload,ciphertext='{"claims":null,'+payload.ciphertext.lstrip()[1:])
    with pytest.raises(DuplicatePayloadKey):
        raw_projection.project_snapshot(raw,as_of=BEFORE,projector_version='4')
    assert len(seen)==2*len(pairs)
    assert storage.read_raw_events(db,projector_version='4')==pairs


def test_suffix_refusal_precedes_cutoff_in_storage_snapshot_and_rebuild(history,tmp_path):
    db, pairs = history
    path = tmp_path/'damaged-copy'
    with closing(sqlite3.connect(path)) as destination:
        db.backup(destination)
    with closing(storage.init_db(path,indexed_projectors={'4'})) as copy:
        env,payload = pairs[-1]
        bad = '{"claims":null,'+payload.ciphertext.lstrip()[1:]
        assert json.loads(bad)==json.loads(payload.ciphertext)
        with copy:
            copy.execute('UPDATE payloads SET ciphertext=? WHERE event_id=?',(bad,env.event_id))
        before = tuple(copy.iterdump())
        for operation in (
            lambda:storage._strict_snapshot(copy,as_of='bad',projector_version='4'),
            lambda:storage.evaluate_whole_view(copy,BEFORE,'4'),
            lambda:storage.read_raw_events(copy,projector_version='4'),
            lambda:storage.rebuild_projection(copy,LATE,'4'),
        ):
            with pytest.raises(DuplicatePayloadKey):
                operation()
            assert not copy.in_transaction and tuple(copy.iterdump())==before
        with pytest.raises(ValueError) as pristine:
            storage.evaluate_whole_view(db,'bad','4')
        with pytest.raises(ValueError) as invalid_time:
            storage.evaluate_whole_view(copy,'bad','4')
        assert type(invalid_time.value) is type(pristine.value) is ValueError
        assert invalid_time.value.args==pristine.value.args
    assert storage.read_raw_events(db,projector_version='4')==pairs


def test_explicit_four_only_and_no_implicit_transaction(history):
    db,pairs = history
    with pytest.raises(TypeError):
        storage._strict_snapshot(db,as_of=LATE)
    for invalid in ['3','04',4,None]:
        with pytest.raises(ValueError):
            storage._strict_snapshot(db,as_of=LATE,projector_version=invalid)
    expected = raw_projection.project_snapshot(pairs,as_of=EARLY,projector_version='4')
    db.execute('SAVEPOINT parent')
    assert storage._strict_snapshot(db,as_of=EARLY,projector_version='4').complete()==expected.complete()
    db.execute('ROLLBACK TO parent')
    db.execute('RELEASE parent')
    assert not db.in_transaction


def test_historical_batch_runs_audit_and_one_raw_replay(tmp_path,monkeypatch):
    home = tmp_path/'agent'
    owner = client.identity('sensor','4')
    client.administer(home,owner,'init')
    with closing(client.Service(home,owner,'input',writable=True)) as svc:
        for i,event in enumerate(agent_demo.submissions().values()):
            monkeypatch.setattr(writer,'clock_now',lambda: EARLY if i<3 else LATE)
            event['payload'] = ' '+json.dumps(event['payload'])+' '
            assert svc.handle(client.encode(event))['status']=='ok'
    audit = client.verify_store.verify_connection
    times = []
    def verify(*args,**kwargs):
        times.append(1)
        return audit(*args,**kwargs)
    monkeypatch.setattr(client.verify_store,'verify_connection',verify)
    seen = count(monkeypatch)
    q = dict(text='North tank',mode='exact',property_id='temperature-C',scope='live',
             max_bytes=4096,max_items=8)
    with closing(client.Service(home,owner,'audit')) as svc:
        result = svc.read('batch',as_of=EARLY,queries=[q,q.copy()])
    assert len(times)==1 and result['position']==3 and result['tip']==5
    assert result['items'][0]==result['items'][1]
    assert [x[0] for x in seen]==list(agent_demo.submissions())
