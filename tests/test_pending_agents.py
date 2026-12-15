"""Two ordinary writers can each be ahead by one event. Reconcile their copies separately."""
from contextlib import closing
from io import BytesIO
from unittest.mock import patch

import pytest

from nyx import discovery_index, storage, writer
from scripts import agent_demo, agent_memory as memory, local_check as check, local_memory as local
from scripts import local_demo, local_recovery as recovery, local_transport as wire

VERSIONS = {'east': '3', 'west': '4'}
STAMP = '2026-10-11T22:00:00+00:00'


def token(home, agent):
    return local.keyfile(home / 'keys' / f'write-{agent}.key')


def requests(agent):
    data = agent_demo.submissions()
    if agent == 'west':
        data['reading']['payload']['claims'][0]['value'] = '39'
        for entry in data.values():
            entry['payload'] = '  ' + memory.encode(entry['payload'])
    return [dict(agent=agent, session='morning' if i < 3 else 'night', request=data[name])
            for i, name in enumerate(('label', 'reading', 'other', 'fix', 'expire'))]


def snapshot(home, agent):
    path = local.store(home, agent) / memory.DB
    with closing(storage.open_readonly(path)) as reader:
        reader.execute('BEGIN')
        anchor = discovery_index.anchor(reader, projector_version=VERSIONS[agent])
        log = tuple(tuple(reader.execute(f'SELECT rowid,* FROM {table} ORDER BY rowid'))
                    for table in ('events', 'payloads'))
        return anchor, log


def retained(home, agent):
    return [check.receipts(home, token(home, agent), wire.encode(frame))['entries'][0]
            for frame in requests(agent)]


def evidence(home, agent, *, pending):
    key = local.keyfile(home / 'keys' / f'read-{agent}.key')
    app = local.Supervisor(home, local.load(home))
    query = dict(local_demo.QUERY, scope='history')
    frame = dict(agent=agent, session='review', request=query)
    reply = app.dispatch(key, wire.encode(frame))
    assert reply['stale'] is pending and reply['complete'] is not pending
    assert reply['position'] == (3 if pending else 4)
    rows = [memory.parse(line) for line in reply['context'].split('\n') if line]
    expected = [('first', '31' if agent == 'east' else '39', 'live' if pending else 'corrected', 'morning')]
    if not pending:
        expected.append(('revised', '13', 'live', 'night'))
    expected.append(('second', '14', 'live', 'morning'))
    assert [(r['candidate_id'], r['value'], r['live_status'], r['support'][0]['session'])
            for r in rows] == expected


def interrupt(home, app, agent):
    version = VERSIONS[agent]
    owner = memory.identity(agent, version)
    key = token(home, agent)
    frames = requests(agent)
    replies = [app.dispatch(key, wire.encode(frame)) for frame in frames[:3]]
    assert all(r['status'] == 'ok' and not r['retry'] for r in replies)

    def prepare(frame):
        fields = {k: v for k, v in frame['request'].items() if k != 'op'}
        return memory.prepare(owner, frame['session'], **fields)

    # Stop between append and publication on the actual owning connection.
    db = app.writers[agent]
    fix = prepare(frames[3])
    original = storage.append_submission(db, fix, version)
    before = snapshot(home, agent)
    assert storage.append_submission(db, fix, version) == original
    with pytest.raises(storage.ProjectionBehindError):
        storage.append_submission(db, prepare(frames[4]), version)
    assert not db.in_transaction and snapshot(home, agent) == before
    assert before[0][0] == 3 and [len(rows) for rows in before[1]] == [4, 4]
    assert original[0].recorded_at == STAMP
    return replies, original[0].event_hash, before


def test_recover_separate_pending_corrections_with_the_same_ids(tmp_path):
    home = tmp_path / 'lab'
    config = local.initialize(home, VERSIONS, 'compact')
    with patch.object(writer, 'clock_now', return_value=STAMP), local.exclusive(home):
        with local.Supervisor(home, config).serving() as app:
            saved = {a: interrupt(home, app, a) for a in VERSIONS}
        pins = {a: local.offline(home, config, 'backup', a, 'incident')['sha256'] for a in VERSIONS}

    assert pins['east'] != pins['west'] and saved['east'][1] != saved['west'][1]
    health = check.deployment(home)
    assert health['status'] == 'pending' and len(health['agents']) == 2
    assert all(r['status'] == 'pending' and r['events'] == 4 and r['published'] == 3
               for r in health['agents'].values())

    copies = {}
    for agent, peer in [('west', 'east'), ('east', 'west')]:
        dest = tmp_path / agent
        args = (home, agent, 'incident', dest)
        with pytest.raises(ValueError):
            recovery.restore_backup(*args, max_db_bytes=64*1024*1024, expected_sha256=pins[peer])
        assert not dest.exists()
        report = recovery.restore_backup(*args, max_db_bytes=64*1024*1024, expected_sha256=pins[agent])
        assert report['restored'] and report['expected_sha256_checked']
        assert report['stale'] and report['published'] == 3 and report['tip'] == 4
        replies, digest, before = saved[agent]
        assert snapshot(dest, agent) == before
        evidence(dest, agent, pending=True)
        rows = retained(dest, agent)
        assert [r['state'] for r in rows] == ['published']*3 + ['pending', 'absent_at_tip']
        assert rows[3] == dict(state='pending', event_hash=digest, position=4)
        key = token(dest, agent)
        with local.exclusive(dest) as active, local.Supervisor(dest, active).serving() as app:
            assert set(active['agents']) == {agent}
            assert app.dispatch(key, wire.encode(requests(peer)[3]))['status'] == 'denied'
            retry = app.dispatch(key, wire.encode(requests(agent)[3]))
            assert retry['retry'] and retry['publication']['stale']
            assert retry['committed']['event_hash'] == digest
        assert snapshot(dest, agent) == before
        data = b''.join(wire.encode(r) + b'\n' for r in [*replies, retry])
        comparison = check.compare_receipts(dest, key, BytesIO(data), max_bytes=len(data))
        assert comparison['status'] == 'attention' and comparison['matched'] == 4
        assert comparison['pending'] == 1 and comparison['unrepresented'] == 0
        copies[agent] = dest, rows, data

    for agent in VERSIONS:
        dest, rows, data = copies[agent]
        with local.exclusive(dest) as active:
            local.offline(dest, active, 'recover', agent)
        anchor, log = snapshot(dest, agent)
        assert anchor[0] == 4 and log == saved[agent][2][1]
        result = check.compare_receipts(dest, token(dest, agent), BytesIO(data), max_bytes=len(data))
        assert result['status'] == 'ok' and result['matched'] == 4 and not result['pending']
        # The receipt set is complete for the log. The refused request remains absent.
        assert retained(dest, agent) == rows[:3] + [dict(rows[3], state='published'), rows[4]]
        absent = check.receipts(dest, token(dest, agent), wire.encode(requests(agent)[4]))
        assert absent['status'] == 'attention' and absent['stale'] is False
        assert absent['tip'] == absent['published'] == 4 and absent['entries'] == [dict(state='absent_at_tip')]
        evidence(dest, agent, pending=False)
        if agent == 'east':
            assert snapshot(copies['west'][0], 'west') == saved['west'][2]
        assert snapshot(home, agent) == saved[agent][2]
        assert memory.checksum(local.backup_path(home, agent, 'incident', create=False) / memory.DB) == pins[agent]
    assert check.deployment(home) == health
