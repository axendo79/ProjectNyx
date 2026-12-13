"""A lost reply is not permission to issue a new write. Check the retained frame first."""
from contextlib import closing
import json
from pathlib import Path
import sqlite3
import subprocess
import sys

import pytest

from nyx import storage
from scripts import agent_demo, agent_memory as memory, local_check as check, verify_store
from scripts import local_memory as local, local_transport as wire


@pytest.fixture(params=['3', '4'])
def lab(tmp_path, request):
    home = tmp_path / 'trial'
    config = local.initialize(home, {'observer': request.param, 'peer': request.param}, 'compact')
    return home, config


def frame(*ids, session='first', agent='observer', **change):
    entries = [agent_demo.submissions()[key] for key in ids]
    entries[-1].update(change)
    request = entries[0] if len(entries) == 1 else dict(op='submit_many', entries=entries)
    return memory.encode(dict(agent=agent, session=session, request=request)).encode()


def invoke(home, raw, label='write-observer', *, code=0):
    result = subprocess.run([sys.executable, '-IBS', str(Path(check.__file__)), '--home', home,
                             '--receipt-key', home / 'keys' / (label + '.key')],
                            input=raw, capture_output=True, timeout=30)
    assert result.returncode == code and not result.stderr
    assert b'North tank' not in result.stdout and b'fixture/' not in result.stdout
    return json.loads(result.stdout)


def test_lost_batch_reply_and_no_side_effects(lab, monkeypatch):
    home, config = lab
    token = local.keyfile(home / 'keys/write-observer.key')
    raw = frame('label', 'reading', 'other')
    assert {e['state'] for e in check.receipts(home, token, raw)['entries']} == {'absent_at_tip'}
    with local.exclusive(home), local.Supervisor(home, config).serving() as app:
        original = app.dispatch(token, raw)
        assert original['status'] == 'ok'
        app.limits = dict(app.limits, events=3)
        path = local.store(home, 'observer') / memory.DB
        with closing(sqlite3.connect(path.as_uri() + '?mode=ro', uri=True)) as db:
            version = db.execute('PRAGMA data_version').fetchone()
            with monkeypatch.context() as guard:
                def forbidden(*args, **kwargs):
                    pytest.fail('read tried to write')
                guard.setattr(storage, 'init_db', forbidden)
                guard.setattr(storage, 'append_submission', forbidden)
                guard.setattr(storage, 'materialize_pending', forbidden)
                result = check.receipts(home, token, raw)
            assert result['entries'] == [dict(state='published', position=i,
                    event_hash=item['committed']['event_hash']) for i, item in enumerate(original['receipts'], 1)]
            assert invoke(home, raw + b'\r\n') == result
            assert db.execute('PRAGMA data_version').fetchone() == version
            retry = app.dispatch(token, raw)
            for earlier, later in zip(original['receipts'], retry['receipts'], strict=True):
                assert later['retry'] and later['committed'] == earlier['committed']
                assert later['payload'] == earlier['payload']
    assert check.receipts(home, token, raw) == result


def test_pending_partial_and_explicit_recovery(lab, monkeypatch):
    home, config = lab
    token = local.keyfile(home / 'keys/write-observer.key')
    raw = frame('label', 'reading', 'other')
    materialize = storage.materialize_pending
    attempts = 0
    def interrupted(*args, **kwargs):
        nonlocal attempts
        attempts += 1
        if attempts == 2:
            raise RuntimeError('simulated loss before publication')
        return materialize(*args, **kwargs)
    with monkeypatch.context() as guard, local.exclusive(home), local.Supervisor(home, config).serving() as app:
        guard.setattr(storage, 'materialize_pending', interrupted)
        assert app.dispatch(token, raw)['uncertain_index'] == 1
    result = invoke(home, raw, code=1)
    assert result['status'] == 'attention' and result['stale']
    assert (result['tip'], result['published']) == (2, 1)
    assert [item['state'] for item in result['entries']] == ['published', 'pending', 'absent_at_tip']
    assert check.receipts(home, token, raw) == result
    with local.exclusive(home), local.Supervisor(home, config).serving() as app:
        again = app.dispatch(token, frame('reading'))
        assert again['retry'] and again['committed']['event_hash'] == result['entries'][1]['event_hash']
        assert check.receipts(home, token, raw) == result
    with local.exclusive(home):
        local.offline(home, config, 'recover', 'observer')
    after = check.receipts(home, token, raw)
    assert not after['stale'] and after['status'] == 'attention'
    assert [e['state'] for e in after['entries']] == ['published', 'published', 'absent_at_tip']


def test_id_key_session_and_payload_conflict(lab):
    home, config = lab
    token = local.keyfile(home / 'keys/write-observer.key')
    with local.Supervisor(home, config).serving() as app:
        assert app.dispatch(token, frame('label'))['status'] == 'ok'
    for bad in [frame('label', event_id='alias'), frame('label', reference='different'),
                frame('label', occurred_at='2026-11-01T01:00:00Z'), frame('label', session='second')]:
        result = check.receipts(home, token, bad)
        assert result['status'] == 'attention' and result['entries'] == [dict(state='unmatched')]
    assert check.receipts(home, token, frame('other'))['entries'] == [dict(state='absent_at_tip')]
    if config['agents']['observer']['projector_version'] == '4':
        changed = ' ' + memory.encode(agent_demo.submissions()['label']['payload'])
        assert check.receipts(home, token, frame('label', payload=changed))['entries'] == [dict(state='unmatched')]


def test_unauthorized_and_malformed_frames(lab):
    home, config = lab
    token = local.keyfile(home / 'keys/write-observer.key')
    for role in ['operator', 'read-observer', 'write-peer']:
        assert invoke(home, frame('label'), role, code=1) == dict(status='denied')
    assert check.receipts(home, token, frame('label', agent='peer')) == dict(status='denied')
    for raw in (b'\xff', b'{"agent":1,"agent":2}', frame('label') + b'\n' + frame('other'),
                b' ' * (wire.INPUT + 1), frame('label', path='../unknown'),
                frame(*(['label'] * 5)), frame('label', op='recall')):
        assert invoke(home, raw, code=1) == dict(status='unavailable')
    assert check.receipts(home, token, frame('label'))['tip'] == 0
    (home / 'keys/read-observer.key').unlink()
    assert invoke(home, frame('label'), code=1) == dict(status='unavailable')


def test_corrupt_derived_store_refuses_diagnostic_without_blocking_exact_retry(lab):
    home, config = lab
    token = local.keyfile(home / 'keys/write-observer.key')
    raw = frame('label')
    with local.Supervisor(home, config).serving() as app:
        first = app.dispatch(token, raw)
        assert first['status'] == 'ok'
    with closing(sqlite3.connect(local.store(home, 'observer') / memory.DB)) as db, db:
        assert db.execute('DELETE FROM o3_mentions').rowcount == 1
    assert invoke(home, raw, code=1) == dict(status='unavailable')
    with local.Supervisor(home, config).serving() as app:
        retry = app.dispatch(token, raw)
        assert retry['retry'] and retry['committed'] == first['committed']
    assert invoke(home, raw, code=1) == dict(status='unavailable')


@pytest.mark.parametrize('damage', ['schema', 'shape'])
def test_invalid_store_layout_has_no_diagnostic_traceback(lab, damage):
    home, config = lab
    token = local.keyfile(home / 'keys/write-observer.key')
    raw = frame('label')
    with local.Supervisor(home, config).serving() as app:
        assert app.dispatch(token, raw)['status'] == 'ok'
    with closing(sqlite3.connect(local.store(home, 'observer') / memory.DB)) as db, db:
        if damage == 'schema':
            db.execute('ALTER TABLE events RENAME COLUMN source_class TO damaged_source_class')
        else:
            assert db.execute("UPDATE payloads SET ciphertext=json_set(ciphertext,'$.text',7)").rowcount == 1
    assert invoke(home, raw, code=1) == dict(status='unavailable')
    assert check.deployment(home)['agents']['observer']['status'] == 'unavailable'
    version = config['agents']['observer']['projector_version']
    path = local.store(home, 'observer') / memory.DB
    ordinary = verify_store.verify_store(path, version)
    inventory = verify_store.verify_discovery(path, projector_version=version)
    for result in ordinary, inventory:
        assert not result['ok'] and result['failures']
    assert ordinary['failures'][-1]['check'] == 'store'
    assert inventory['failures'][-1]['location'] == 'o3_inventory'


@pytest.mark.parametrize('interrupt', [False, True])
def test_oversized_receipts_after_commit_and_explicit_recovery(lab, interrupt, monkeypatch):
    home, config = lab
    token = local.keyfile(home / 'keys/write-observer.key')
    short = frame('label', 'reading', 'other')
    wide = frame('label', event_id='é' * 15500, entity_refs=['s2'],
                 payload=dict(mention_id='m2', subject_id='s2', text='Public gauge', link_state='constitutive'))
    mixed = frame('label', 'reading', 'other', 'fix')
    assert max(map(len, (short, wide, mixed))) <= wire.INPUT

    def fail(*args, **kwargs):
        raise RuntimeError('synthetic publication interruption')

    with local.exclusive(home), local.Supervisor(home, config).serving() as app:
        for raw in (short, wide):
            assert wire.response(app.dispatch(token, raw))[0] == 200
        # Long tip metadata, repeated across three small retry receipts.
        limited = dict(status='limit', complete=False, retain_requests=True)
        for _ in range(2):
            code, body = wire.response(app.dispatch(token, short))
            assert code == 413 and json.loads(body) == limited
            assert check.receipts(home, token, short)['tip'] == 4
        with monkeypatch.context() as patch:
            if interrupt:
                patch.setattr(storage, 'materialize_pending', fail)
            reply = app.dispatch(token, mixed)
        assert app.stopping is interrupt
        assert len(wire.encode(reply)) > wire.OUTPUT
        if interrupt:
            assert reply['uncertain_index'] == 3
            limited['uncertain_index'] = 3
        code, body = wire.response(reply)
        assert code == 413 and len(body) <= wire.OUTPUT
        assert json.loads(body) == limited

    saved = check.receipts(home, token, mixed)
    assert (saved['tip'], saved['published']) == (5, 4 if interrupt else 5)
    assert [item['state'] for item in saved['entries']] == ['published'] * 3 + [
        'pending' if interrupt else 'published']
    hashes = [item['event_hash'] for item in saved['entries']]
    with local.exclusive(home), local.Supervisor(home, config).serving() as app:
        reply = app.dispatch(token, mixed)
        assert wire.response(reply)[0] == 200
        assert all(row['retry'] and row['publication']['stale'] is interrupt for row in reply['receipts'])
        assert [row['committed']['event_hash'] for row in reply['receipts']] == hashes
        assert check.receipts(home, token, mixed) == saved
    if interrupt:
        with local.exclusive(home):
            local.offline(home, config, 'recover', 'observer')
    after = check.receipts(home, token, mixed)
    assert after['tip'] == after['published'] == 5 and after['status'] == 'ok'
    assert [item['event_hash'] for item in after['entries']] == hashes


def test_bounded_fallback_only_copies_a_matching_batch_index():
    for index in [True, -1, 2, 1.0, '1', 10**60, 0]:
        reply = dict(status='unavailable', retain_requests=True, uncertain_index=index,
                     receipts=[dict(content='é' * wire.OUTPUT)])
        code, body = wire.response(reply)
        assert code == 413
        assert json.loads(body) == dict(status='limit', complete=False, retain_requests=True)
    for count in [0, 1, 11]:
        reply = dict(status='error', retain_requests=True, uncertain_index=count,
                     receipts=[{}] * count, content='x' * wire.OUTPUT)
        assert json.loads(wire.response(reply)[1])['uncertain_index'] == count
