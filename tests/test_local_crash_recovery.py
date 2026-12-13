"""Lose a real service process mid-batch. Inspect first and recover only a verified copy."""
from io import BytesIO
from pathlib import Path
import subprocess

import pytest

from scripts import agent_demo, agent_memory as memory, local_check as check, local_demo as demo
from scripts import local_memory as local, local_recovery as recovery, local_transport as wire

# Only the disposable child has an abrupt exit. Exercise the normal service
# entry point, locking, authentication, framing, writer and publication path.
CHILD = """
import os, sys
sys.path.insert(0, sys.argv.pop(1))
from scripts import local_memory as local
stage = sys.argv.pop(1)
storage = local.storage
original = storage.append_submission
submit = local.memory.Service.submit
response = local.wire.response

def stop(conn, active):
    os._exit(79 if conn.in_transaction == active else 78)

def append(conn, request, projector_version):
    if request[0].event_id == 'fix':
        target = {'append': 'INSERT INTO PAYLOADS',
                  'publication': 'INSERT INTO CANDIDATE_RELATIONS'}.get(stage)
        if target:
            def trace(sql):
                if sql.upper().startswith(target):
                    stop(conn, True)
            conn.set_trace_callback(trace)
    result = original(conn, request, projector_version)
    if request[0].event_id == 'fix' and stage == 'committed':
        stop(conn, False)
    return result

def publish(service, fields):
    answer = submit(service, fields)
    if stage == 'published' and fields['event_id'] == 'fix':
        stop(service.db, False)
    return answer

def respond(answer):
    code, body = response(answer)
    if stage == 'reply' and code == 200 and len(answer['receipts']) == 4:
        os._exit(79)
    return code, body

storage.append_submission = append
local.memory.Service.submit = publish
local.wire.response = respond
sys.exit(local.main())
"""


def request(version, session, *names):
    entries = [agent_demo.submissions()[name] for name in names]
    if version == '4':
        for item in entries:
            item['payload'] = '  ' + memory.encode(item['payload'])
    return dict(agent='observer', session=session, request=dict(op='submit_many', entries=entries))


def write(home):
    return 'stdio', '--home', home, '--key-file', home / 'keys/write-observer.key'


def inspect(home, raw, key='write-observer'):
    return check.receipts(home, local.keyfile(home / f'keys/{key}.key'), raw)


def assert_history(copy, tip, published, observed):
    frame = dict(agent='observer', session='third', request=dict(demo.QUERY, scope='history'))
    reply, = demo.cli('stdio', '--home', copy, '--key-file', copy / 'keys/read-observer.key', frames=[frame])
    assert (reply['tip'], reply['position'], reply['published']) == (tip, published, published)
    assert reply['prefix_hash'] == observed['entries'][published-2]['event_hash']
    assert reply['stale'] is (published != tip) and reply['complete'] is (published == tip)
    assert not reply['truncated']
    rows = [memory.parse(line) for line in reply['context'].splitlines()]
    expected = [('first', '31', 'live', 'reading', 2, None),
                ('second', '14', 'live', 'other', 3, None)]
    if published >= 4:
        expected[0] = ('first', '31', 'corrected', 'reading', 2, 'fix')
        expected.insert(1, ('revised', '13', 'live', 'fix', 4, None))
    if published == 5:
        expected[-1] = ('second', '14', 'expired', 'other', 3, 'expire')
    for row, (cid, value, state, eid, position, ending) in zip(rows, expected, strict=True):
        assert (row['candidate_id'], row['value'], row['live_status']) == (cid, value, state)
        assert (row['ending']['event_id'] if row['ending'] else None) == ending
        support, = row['support']
        assert (support['event_id'], support['position'], support['session']) == (eid, position, 'evening')
        assert support['event_hash'] == observed['entries'][position-2]['event_hash']
        assert support['source'] == 'fixture/' + eid


@pytest.mark.parametrize('version', ['3', '4'])
@pytest.mark.parametrize('stage,tip,published', [
    ('append', 3, 3), ('committed', 4, 3), ('publication', 4, 3),
    ('published', 4, 4), ('reply', 5, 5)])
def test_abrupt_batch_exit_and_independent_recovery(tmp_path, version, stage, tip, published):
    source, copy = tmp_path / 'source', tmp_path / 'copy'
    local.initialize(source, {'observer': version, 'peer': version}, 'compact')
    first, = demo.cli(*write(source), frames=[request(version, 'morning', 'label')])
    names = ('reading', 'other', 'fix', 'expire')
    batch = request(version, 'evening', *names)
    raw = wire.encode(batch)
    child = subprocess.run([demo.PYTHON, '-IBS', '-c', CHILD, Path(local.__file__).resolve().parents[1],
                            stage, *write(source)], input=raw + b'\n', cwd=tmp_path,
                           capture_output=True, timeout=90)
    assert (child.returncode, child.stdout, child.stderr) == (79, b'', b'')

    # Check retained originals before opening any writer on either home.
    assert inspect(source, raw, 'write-peer') == {'status': 'denied'}
    assert inspect(source, raw, 'read-observer') == {'status': 'denied'}
    observed = inspect(source, raw)
    assert (observed['tip'], observed['published'], observed['stale']) == (tip, published, tip != published)
    assert observed['status'] == ('ok' if tip == 5 else 'attention')
    assert [r['state'] for r in observed['entries']] == (
        ['published'] * (published - 1) + ['pending'] * (tip - published) + ['absent_at_tip'] * (5 - tip))
    assert [r['position'] for r in observed['entries'] if 'position' in r] == list(range(2, tip + 1))
    assert all(r == {'state': 'absent_at_tip'} for r in observed['entries'][tip-1:])
    wrong = wire.encode(dict(batch, session='morning'))
    assert all(r == {'state': 'unmatched'} for r in inspect(source, wrong)['entries'][:tip-1])

    with local.exclusive(source) as config:
        # Probe the former writer's OS lock without opening a source writer.
        with local.writer.acquire(local.store(source, 'observer') / memory.DB):
            archive = local.offline(source, config, 'backup', 'observer', 'incident')
    restored = recovery.restore_backup(source, 'observer', 'incident', copy, max_db_bytes=64*1024*1024,
                                       expected_sha256=archive['sha256'])
    assert restored['restored'] and restored['expected_sha256_checked']
    assert inspect(copy, raw) == observed
    assert_history(copy, tip, published, observed)
    # Retry only the known committed part on the disposable copy. If append
    # was interrupted, resubmitting the entire batch would add new events.
    known = request(version, 'evening', *names[:tip-1])
    retry, = demo.cli(*write(copy), frames=[known])
    assert inspect(copy, raw) == observed
    for match, saved in zip(retry['receipts'], observed['entries'][:tip-1], strict=True):
        assert match['retry'] is True and match['committed']['event_hash'] == saved['event_hash']
    replies = wire.encode(first) + b'\n' + wire.encode(retry) + b'\n'
    key = local.keyfile(copy / 'keys/write-observer.key')

    def compare():
        return check.compare_receipts(copy, key, BytesIO(replies), max_bytes=len(replies))

    before = compare()
    assert before['matched'] == tip and before['pending'] == tip - published
    with local.exclusive(copy) as config:
        local.offline(copy, config, 'recover', 'observer')
    after = compare()
    assert after['status'] == 'ok' and after['tip'] == after['published'] == after['matched'] == tip
    assert_history(copy, tip, tip, observed)
    current = inspect(copy, raw)
    assert current['status'] == ('ok' if tip == 5 else 'attention')
    assert current['stale'] is False and current['tip'] == current['published'] == tip
    assert current['entries'] == [dict(r, state='published') if 'position' in r else r
                                  for r in observed['entries']]
    assert inspect(source, raw) == observed
