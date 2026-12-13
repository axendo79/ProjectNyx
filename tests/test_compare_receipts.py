"""Compare retained responses across sessions in one independent read transaction."""
from contextlib import closing
from copy import deepcopy
from io import BytesIO
import json
import sqlite3
import subprocess
import sys
from unittest.mock import patch

import pytest

from nyx import storage, writer
from scripts import agent_demo, agent_memory as memory, local_check as check, local_memory as local
from scripts import local_transport as wire


def lines(*records):
    return b''.join(wire.encode(row) + b'\n' for row in records)


def invoke(home, data, *, key='write-one', ok=False, budget=None):
    command = [sys.executable, '-IBS', check.__file__, '--home', str(home), '--compare-key',
               str(home/'keys'/f'{key}.key'), '--max-receipt-bytes', str(len(data) if budget is None else budget)]
    result = subprocess.run(command, input=data, capture_output=True, timeout=60)
    assert result.returncode == (0 if ok else 1) and not result.stderr
    assert len(result.stdout) < 512 and b'fixture' not in result.stdout and b'morning' not in result.stdout
    return json.loads(result.stdout)


def history(home, version, *, indent='', pending=False):
    config = local.initialize(home, {'one': version, 'peer': '4'}, 'compact')
    requests = agent_demo.submissions()
    if version == '4':
        for req in requests.values():
            req['payload'] = indent + memory.encode(req['payload'])

    def send(session, request):
        body = memory.encode(dict(session=session, agent='one', request=request)).encode()
        return app.dispatch(local.keyfile(home / 'keys/write-one.key'), body)

    with patch.object(writer, 'clock_now', return_value='2026-11-10T03:00:00Z'):
        with local.exclusive(home), local.Supervisor(home, config).serving() as app:
            morning = send('morning', dict(op='submit_many', entries=[requests['label'], requests['reading']]))
            day = send('day', requests['other'])
            late = send('evening', requests['fix'])
            if pending:
                with patch.object(storage, 'materialize_pending', side_effect=RuntimeError):
                    assert send('night', requests['expire'])['uncertain_index'] == 0
        with local.exclusive(home), local.Supervisor(home, config).serving() as app:
            night = send('night', requests['expire'])
            assert night['retry'] is pending
            again = send('day', requests['other'])
            assert again['retry']
    return [morning, day, late, night, again]


@pytest.mark.parametrize('version', ['3', '4'])
def test_one_snapshot_and_multiple_sessions(tmp_path, version, monkeypatch):
    home, target = tmp_path / 'one', tmp_path / 'restored'
    frames = history(home, version, pending=True)
    data = lines(*frames)
    with local.exclusive(home) as config:
        local.offline(home, config, 'backup', 'one', 'week')
        local.offline(home, config, 'restore', 'one', 'week', target)
    path = local.store(target, 'one') / memory.DB
    before = memory.checksum(path)
    with monkeypatch.context() as guard:
        guard.setattr(storage, 'init_db', lambda *a, **k: pytest.fail('writer'))
        guard.setattr(storage, 'materialize_pending', lambda *a, **k: pytest.fail('publication'))
        verify = memory.verify_store.verify_connection
        with patch.object(memory.verify_store, 'verify_connection', wraps=verify) as audit:
            report = check.compare_receipts(target, local.keyfile(target/'keys/write-one.key'),
                                            BytesIO(data), max_bytes=len(data))
            assert audit.call_count == 1
    assert report == invoke(target, data)
    assert report['status'] == 'attention' and report['tip'] == 5 and report['published'] == 4
    assert report['distinct'] == report['matched'] == 5 and report['duplicates'] == 1
    assert report['pending'] == 1 and report['unrepresented'] == report['absent_at_tip'] == 0
    assert report['unchecked'] and report['stale'] and memory.checksum(path) == before
    with local.exclusive(target) as config:
        local.offline(target, config, 'recover', 'one')
    complete = invoke(target, lines(*reversed(frames)).replace(b'\n', b'\r\n'), ok=True)
    assert complete['matched'] == complete['published'] == 5 and not complete['stale']
    assert invoke(home, data) == report
    partial = invoke(target, lines(*frames[:3]))
    assert partial['unrepresented'] == 1 and partial['matched'] == 4


def test_equal_envelopes_different_raw_payloads(tmp_path):
    first, second = tmp_path / 'plain', tmp_path / 'whitespace'
    plain = history(first, '4')
    spaced = history(second, '4', indent=' \n')
    assert plain[1]['committed'] == spaced[1]['committed']
    assert plain[1]['payload']['ciphertext'] != spaced[1]['payload']['ciphertext']
    assert invoke(second, lines(*spaced), ok=True)['matched'] == 5
    result = invoke(second, lines(*plain))
    assert result['matched'] == 0 and result['unmatched'] == 5
    assert result['absent_at_tip'] == result['unrepresented'] == 0


def test_authorization_rollbacks_and_conflicting_retries(tmp_path):
    home = tmp_path / 'one'
    frames = history(home, '3')
    empty = tmp_path / 'empty'
    local.initialize(empty, {'one': '3'}, 'compact')
    missing = invoke(empty, lines(*frames))
    assert missing['absent_at_tip'] == 5 and missing['tip'] == 0
    for key in ('write-peer', 'read-one', 'operator'):
        assert invoke(home, lines(*frames), key=key) == {'status': 'denied'}
    changed = deepcopy(frames)
    changed[1]['committed']['recorded_at'] = '2026-11-10T03:01:00Z'
    assert invoke(home, lines(*changed[:-1]))['unmatched'] == 1
    assert invoke(home, lines(*changed)) == {'status': 'unavailable'}
    changed = deepcopy(frames[:-1])
    changed[2]['session'] = 'morning'
    assert invoke(home, lines(*changed))['unmatched'] == 1


def test_malformed_and_damaged_store_redacted(tmp_path):
    home = tmp_path / 'one'
    frames = history(home, '4')
    data = lines(*frames)
    assert invoke(home, data, budget=len(data)-1) == {'status': 'unavailable'}
    for raw in (b'\n', b'\xff', b'{"status":"ok","status":"ok"}', data+b'\n', lines({'status': 'error'}),
                lines(dict(frames[1], payload=None)), lines({'status': 'ok', 'receipts': []}),
                lines(dict(frames[1], payload=dict(frames[1]['payload'], redacted=0.0))),
                b' '*wire.OUTPUT + b'{}'):
        assert invoke(home, raw) == {'status': 'unavailable'}
    path = local.store(home, 'one') / memory.DB
    with closing(sqlite3.connect(path)) as db, db:
        db.execute('DELETE FROM o3_mentions')
    before = memory.checksum(path)
    assert invoke(home, data) == {'status': 'unavailable'}
    assert memory.checksum(path) == before


def test_advancing_log_does_not_change_comparison(tmp_path, monkeypatch):
    from contextlib import contextmanager

    home = tmp_path / 'lab'
    version = '4'
    local.initialize(home, {'one': version}, 'compact')
    path = local.store(home, 'one')
    owner = memory.identity('one', version)
    data = agent_demo.submissions()
    token = local.keyfile(home/'keys/write-one.key')
    real = memory.checked
    with closing(memory.Service(path, owner, 'owner', writable=True)) as service:
        saved = lines(service.handle(memory.encode(data['label'])))

        @contextmanager
        def advance(*args):
            with real(*args) as snapshot:
                service.handle(memory.encode(data['reading']))
                yield snapshot

        with monkeypatch.context() as change:
            change.setattr(memory, 'checked', advance)
            prior = check.compare_receipts(home, token, BytesIO(saved), max_bytes=len(saved))
        assert prior['status'] == 'ok' and prior['tip'] == 1
        latest = check.compare_receipts(home, token, BytesIO(saved), max_bytes=len(saved))
        assert latest['status'] == 'attention' and latest['tip'] == 2 and latest['unrepresented'] == 1


def test_bounds_and_denial_precede_any_log_access(tmp_path, monkeypatch):
    home = tmp_path / 'lab'
    local.initialize(home, {'one': '3'}, 'compact')
    read = local.keyfile(home/'keys/read-one.key')
    write = local.keyfile(home/'keys/write-one.key')
    monkeypatch.setattr(memory, 'checked', lambda *a: pytest.fail('opened a store'))
    frame = BytesIO(b'x'*200)
    assert check.compare_receipts(home, read, frame, max_bytes=4) == {'status': 'denied'}
    assert frame.tell() == 0
    with pytest.raises(ValueError):
        check.compare_receipts(home, write, frame, max_bytes=4)
    assert frame.tell() == 5
