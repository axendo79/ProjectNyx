"""Compare a bounded, caller-retained sequence of writes without submitting them."""
from contextlib import closing
from io import BytesIO
import json
import sqlite3
import subprocess
import sys
from unittest.mock import patch

import pytest

from nyx import storage
from scripts import agent_memory as memory, local_check as check, local_memory as local
from scripts import local_transport as wire
from test_local_receipts import frame


@pytest.fixture(params=['3', '4'])
def lab(tmp_path, request):
    home = tmp_path / 'lab'
    config = local.initialize(home, {'observer': request.param, 'peer': request.param}, 'compact')
    token = local.keyfile(home/'keys/write-observer.key')
    with local.exclusive(home), local.Supervisor(home, config).serving() as app:
        yield home, token, app, request.param


def check_all(lab, data, **kw):
    home, key, *_ = lab
    return check.compare_requests(home, key, BytesIO(data), max_bytes=kw.get('budget', len(data)))


def invoke(home, raw, *, code, role='write-observer', limit=None, extra=()):
    args = [sys.executable, '-IBS', check.__file__, '--home', home, '--journal-key',
            home/'keys'/f'{role}.key', '--max-journal-bytes', str(len(raw) if limit is None else limit)]
    run = subprocess.run([*args, *extra], input=raw, capture_output=True, timeout=60)
    assert run.returncode == code
    if code == 2:
        assert not run.stdout
        return
    assert not run.stderr and run.stdout.endswith(b'\n') and len(run.stdout) <= wire.OUTPUT
    assert len(run.stdout.splitlines()) == 1 and b'fixture/' not in run.stdout
    assert b'observer' not in run.stdout and b'morning' not in run.stdout
    return json.loads(run.stdout)


def test_one_audited_snapshot_retains_frame_order_and_repeated_positions(lab, monkeypatch):
    home, token, app, version = lab
    first = frame('label', 'reading', session='morning')
    second = frame('other', 'fix', session='evening')
    assert app.dispatch(token, first)['status'] == app.dispatch(token, second)['status'] == 'ok'
    expected = [check.receipts(home, token, f)['entries'] for f in (second, first, second)]
    raw = b'\r\n'.join([second, first, second])
    with closing(sqlite3.connect(local.store(home, 'observer') / memory.DB)) as db:
        prior = db.execute('PRAGMA data_version').fetchone()
        with monkeypatch.context() as guard:
            for name in ('init_db', 'append_submission', 'materialize_pending'):
                guard.setattr(storage, name, lambda *a, **kw: pytest.fail('opened writer'))
            with patch.object(memory.verify_store, 'verify_connection',
                              wraps=memory.verify_store.verify_connection) as audit:
                report = check_all(lab, raw)
            assert audit.call_count == 1
        assert invoke(home, raw, code=0) == report
        assert db.execute('PRAGMA data_version').fetchone() == prior
    assert report['status'] == 'ok' and report['projector_version'] == version
    assert report['frames'] == expected and report['requests'] == 6 and report['unchecked']
    assert report['published'] == report['tip'] == report['matched'] == 4
    assert report['unrepresented'] == 0 and report['stale'] is False
    partial = check_all(lab, first + b'\n' + first)
    assert partial['status'] == 'attention' and partial['matched'] == partial['unrepresented'] == 2
    # Even full log coverage cannot excuse a conflicting request with the same ID.
    extra = frame('fix', session='changed')
    conflict = check_all(lab, raw + b'\n' + extra)
    assert conflict['status'] == 'attention' and conflict['matched'] == 4
    assert conflict['frames'][-1] == [dict(state='unmatched')]


def test_pending_absent_and_changed_requests_cannot_be_substituted(lab):
    home, key, app, version = lab
    first = frame('label', session='morning')
    rest = frame('reading', 'other', session='night')
    assert app.dispatch(key, first)['status'] == 'ok'
    with patch.object(storage, 'materialize_pending', side_effect=RuntimeError):
        assert app.dispatch(key, rest)['uncertain_index'] == 0
    changes = [frame('reading', session='morning'), frame('label', event_id='alias', session='morning')]
    if version == '4':
        changed = ' ' + memory.encode(memory.parse(first.decode())['request']['payload'])
        changes.append(frame('label', session='morning', payload=changed))
    raw = b'\n'.join([first, rest, *changes]) + b'\n'
    report = check_all(lab, raw)
    assert report['status'] == 'attention' and report['stale'] and report['published'] == 1
    assert report['tip'] == report['matched'] == 2 and not report['unrepresented']
    assert [e['state'] for row in report['frames'] for e in row] == [
        'published', 'pending', 'absent_at_tip', *['unmatched']*len(changes)]
    assert invoke(home, raw, code=1) == report
    assert check.receipts(home, key, rest)['entries'] == report['frames'][1]


def test_publication_after_audit_does_not_mix_frames(lab):
    _, key, app, _ = lab
    first, second = frame('label'), frame('reading')
    app.dispatch(key, first)
    data = first + b'\n' + second
    original = check.retained

    def advancing(*args):
        if args[1][0].event_id == 'reading':
            assert app.dispatch(key, second)['status'] == 'ok'
        return original(*args)

    with patch.object(check, 'retained', advancing):
        report = check_all(lab, data)
    assert report['tip'] == report['published'] == 1 and report['status'] == 'attention'
    assert report['frames'][-1] == [dict(state='absent_at_tip')]
    assert check_all(lab, data)['status'] == 'ok'


def test_budget_and_authorization_precede_audit(lab):
    home, key, app, _ = lab
    first = frame('label')
    assert app.dispatch(key, first)['status'] == 'ok'
    exact = first.ljust(wire.INPUT, b' ') + b'\r\n'
    assert check_all(lab, exact)['status'] == 'ok'
    with patch.object(memory, 'checked', side_effect=AssertionError('unexpected audit')):
        for budget in (len(exact)-1, True, 0, -1, 1.0):
            with pytest.raises(ValueError):
                check_all(lab, exact, budget=budget)
        for bad in [b'', b'\xff', b'{}', b' ', b'{"agent":"x","agent":"x"}',
                    first+b'\r ', first.ljust(wire.INPUT + 1),
                    frame('label', op='recall'), frame(*(['label'] * 5))]:
            with pytest.raises((TypeError, ValueError)):
                check_all(lab, first + b'\n' + bad + b'\n')
        assert check_all(lab, first + b'\n' + frame('other', agent='peer')) == dict(status='denied')
        for role in ['operator', 'read-observer', 'write-peer']:
            token = local.keyfile(home/'keys'/f'{role}.key')
            assert check.compare_requests(home, token, BytesIO(first), max_bytes=len(first)) == dict(status='denied')
    assert invoke(home, exact, code=1, limit=len(exact)-1) == dict(status='unavailable')
    assert invoke(home, first, code=1, role='read-observer') == dict(status='denied')
    assert invoke(home, first+b'\n{', code=1) == dict(status='unavailable')
    for conflict in [('--smoke',), ('--max-receipt-bytes', '40'), ('--receipt-key', 'irrelevant')]:
        invoke(home, first, code=2, extra=conflict)


def test_refuse_damaged_copy_without_repair(lab):
    home, key, app, _ = lab
    raw = frame('label')
    assert app.dispatch(key, raw)['status'] == 'ok'
    with closing(sqlite3.connect(local.store(home, 'observer') / memory.DB)) as db, db:
        assert db.execute('DELETE FROM o3_mentions').rowcount == 1
    assert invoke(home, raw, code=1) == dict(status='unavailable')
    assert app.dispatch(key, raw)['retry']


def test_requested_identity_is_distinct_from_matching_coverage(lab):
    _, key, app, _ = lab
    first, second = frame('label'), frame('reading')
    assert app.dispatch(key, first)['status'] == app.dispatch(key, second)['status'] == 'ok'
    changed = frame('reading', session='other')
    report = check_all(lab, first + b'\n' + changed)
    assert report['requests'] == report['tip'] == 2 and report['status'] == 'attention'
    assert report['unrepresented'] == 0 and report['matched'] == 1
    assert report['frames'][1] == [dict(state='unmatched')]
    # A journal of requests does not prove they were ever submitted.
    new = check_all(lab, frame('other') + b'\n' + frame('other', session='other'))
    assert new['frames'] == [[dict(state='absent_at_tip')]] * 2 and new['unrepresented'] == 2


def test_occurrence_limit_applies_to_duplicate_attempts_and_caps_output(lab):
    _, key, app, _ = lab
    raw = frame('label')
    assert app.dispatch(key, raw)['status'] == 'ok'
    many = (raw + b'\n') * 512
    answer = check_all(lab, many)
    assert answer['requests'] == 512 and answer['matched'] == 1 and answer['status'] == 'ok'
    assert len(wire.encode(answer)) + 1 < wire.OUTPUT
    with patch.object(memory, 'checked', side_effect=AssertionError('unexpected audit')):
        with pytest.raises(ValueError):
            check_all(lab, many + raw)


def test_only_identical_prepared_attempts_share_work_in_one_journal(lab):
    _, token, app, version = lab
    label = frame('label')
    reading = frame('reading')
    changed = frame('reading', session='elsewhere')
    conflict = frame('reading', reference='other')
    frames = [label, reading, changed, conflict, reading, frame('label', 'reading'), changed]
    if version == '4':
        raw = ' ' + memory.encode(memory.parse(reading.decode())['request']['payload'])
        frames.extend([frame('reading', payload=raw)] * 2)
    assert app.dispatch(token, label)['status'] == 'ok'
    journal = b'\n'.join(frames)
    earlier = check_all(lab, journal)
    assert earlier['frames'][1] == [dict(state='absent_at_tip')]
    assert app.dispatch(token, reading)['status'] == 'ok'
    expected = [check.receipts(lab[0], token, f)['entries'] for f in frames]
    with patch.object(check, 'retained', wraps=check.retained) as lookups:
        result = check_all(lab, journal)
    assert result['frames'] == expected and result['status'] == 'attention'
    assert result['matched'] == 2 and result['unrepresented'] == 0
    assert lookups.call_count == (5 if version == '4' else 4)
    result['frames'][1][0].clear()
    result['frames'][2][0].clear()
    for index in [4, 5, 6]:
        assert result['frames'][index] == expected[index]


def test_duplicate_failures_never_survive_into_another_snapshot(lab):
    _, token, app, _ = lab
    label = frame('label')
    data = b'\n'.join([label, label])
    with patch.object(check, 'retained', side_effect=ValueError('interrupted')):
        with pytest.raises(ValueError, match='interrupted'):
            check_all(lab, data)
    pending = check_all(lab, data)
    assert pending['matched'] == 0 and pending['status'] == 'attention'
    assert app.dispatch(token, label)['status'] == 'ok'
    assert check_all(lab, data)['status'] == 'ok'
