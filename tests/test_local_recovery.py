"""Isolated recovery uses a trusted external receipt, never a hash supplied by the copy."""
from contextlib import closing
import json
import sqlite3
import subprocess
import sys

import pytest

from nyx import storage
from scripts import agent_demo as fixtures, agent_memory as memory
from scripts import local_check, local_memory as local, local_recovery as recovery


@pytest.fixture(params=['3', '4'])
def lab(tmp_path, request):
    live = tmp_path / 'source'
    config = local.initialize(live, {'agent': request.param, 'peer': '4'}, 'compact')
    return live, config, memory.identity('agent', request.param)


def pin(record):
    return {key: record['receipt'][key] for key in ('pin', 'agent', 'projector_version', 'profile', 'db_bytes')}


def inventory(path):
    return {item.relative_to(path): memory.checksum(item) for item in path.rglob('*') if item.is_file()}


def add(home, owner, *ids):
    entries = fixtures.submissions()
    if owner['projector_version'] == '4':
        for entry in entries.values():
            entry['payload'] = '  ' + json.dumps(entry['payload'], indent=2)
    with closing(memory.Service(local.store(home, 'agent'), owner, 'day', writable=True)) as client:
        return [client.handle(memory.encode(entries[eid])) for eid in ids]


def read(home, owner):
    with closing(memory.Service(local.store(home, 'agent'), owner, 'evening')) as service:
        return [service.read('sessions'), service.read('event', event_id='reading'),
                service.read('recall', text='North tank', mode='exact', property_id='temperature-C',
                             scope='history', max_bytes=8192, max_items=8)]


@pytest.mark.parametrize('empty', [True, False])
def test_no_source_home_new_keys_and_full_evidence(lab, tmp_path, empty):
    home, config, owner = lab
    if not empty:
        add(home, owner, 'label', 'reading', 'other', 'fix', 'expire')
        before = read(home, owner)
    archive, new = tmp_path / 'copy', tmp_path / 'new'
    # The supervisor owns a persistent lockfile once it has run.
    with local.exclusive(home):
        pass
    original = inventory(home)
    receipt = recovery.export(home, 'agent', archive)
    assert receipt['tip'] == receipt['published'] == (0 if empty else 5)
    assert inventory(home) == original
    saved = inventory(archive)
    assert set(map(str, saved)) == {'identity.json', 'sha256', 'agent.sqlite'}
    home.rename(tmp_path / 'absent')
    assert not home.exists()
    check = recovery.inspect(archive, **pin(receipt))
    assert check['audit'] == receipt['audit'] and not check['restored']
    restored = recovery.inspect(archive, **pin(receipt), destination=new)
    assert restored['restored'] and restored['tip_hash'] == receipt['tip_hash']
    current = local.load(new)
    assert set(current['agents']) == {'agent'} and current['profile'] == 'compact'
    assert current['operator'] != config['operator']
    for role in ('read', 'write'):
        assert current['agents']['agent'][role] != config['agents']['agent'][role]
    if not empty:
        assert read(new, owner) == before
    assert inventory(archive) == saved


def test_tied_pending_and_explicit_reconciliation(lab, tmp_path, monkeypatch):
    home, _, owner = lab
    first, = add(home, owner, 'label')
    with monkeypatch.context() as fake:
        def lost(*args):
            raise RuntimeError('interrupted')
        fake.setattr(storage, 'materialize_pending', lost)
        with pytest.raises(RuntimeError):
            add(home, owner, 'reading')
    archive, new = tmp_path / 'copy', tmp_path / 'new'
    receipt = recovery.export(home, 'agent', archive)
    restored = recovery.inspect(archive, **pin(receipt), destination=new)
    assert restored['tip'] == 2 and restored['published'] == 1 and restored['stale']
    retry, = add(new, owner, 'reading')
    assert retry['retry'] and retry['publication']['stale']
    assert retry['committed']['recorded_at'] == first['committed']['recorded_at']
    state = local_check.deployment(new)
    assert state['status'] == 'pending' and state['agents']['agent']['published'] == 1
    local.offline(new, local.load(new), 'recover', 'agent')
    assert local_check.deployment(new)['status'] == 'ok'
    assert read(new, owner)[2]['live'] == 1
    assert local_check.deployment(home)['status'] == 'pending'


def test_corrupt_and_wrong_identity_copies_refused_before_sql(lab, tmp_path, monkeypatch):
    home, _, owner = lab
    archive, target = tmp_path / 'copy', tmp_path / 'target'
    add(home, owner, 'label', 'reading')
    params = pin(recovery.export(home, 'agent', archive))
    def early(*args):
        pytest.fail('opened an unpinned database')
    monkeypatch.setattr(storage, 'open_readonly', early)
    for changed in [dict(profile='standard'), dict(agent='peer'), dict(projector_version=(
            '4' if owner['projector_version'] == '3' else '3')), dict(pin='0' * 64),
            dict(db_bytes=params['db_bytes'] - 1)]:
        with pytest.raises(ValueError):
            recovery.inspect(archive, **dict(params, **changed), destination=target)
    db = archive / memory.DB
    raw = bytearray(db.read_bytes())
    raw[-1] ^= 1
    db.write_bytes(raw)
    (archive / 'sha256').write_text(memory.checksum(db), encoding='ascii')
    with pytest.raises(ValueError):
        recovery.inspect(archive, **params, destination=target)
    assert not target.exists()


def test_old_archive_and_equal_count_fork(lab, tmp_path):
    home, _, owner = lab
    early, latest = tmp_path / 'early', tmp_path / 'latest'
    fork, duplicate = tmp_path / 'fork', tmp_path / 'duplicate'
    add(home, owner, 'label')
    start = recovery.export(home, 'agent', early)
    recovery.inspect(early, **pin(start), destination=duplicate)
    add(home, owner, 'reading')
    add(duplicate, owner, 'other')
    end = recovery.export(home, 'agent', latest)
    forked = recovery.export(duplicate, 'agent', fork)
    assert end['tip'] == forked['tip'] and end['tip_hash'] != forked['tip_hash']
    for path in (early, fork):
        with pytest.raises(ValueError):
            recovery.inspect(path, **pin(end))
    assert recovery.inspect(early, **pin(start))['tip'] == 1


def test_unsafe_paths_and_replacement(lab, tmp_path, monkeypatch):
    home, _, owner = lab
    add(home, owner, 'label', 'reading')
    archive, new = tmp_path / 'copy', tmp_path / 'restore'
    params = pin(recovery.export(home, 'agent', archive))
    with pytest.raises(ValueError):
        recovery.inspect(archive, **params, destination=archive / 'nested')
    with pytest.raises(ValueError):
        recovery.inspect(archive, **params, destination=home)
    with pytest.raises(ValueError):
        recovery.export(home, 'agent', home / 'archives/new')
    journal = archive / 'agent.sqlite-wal'
    journal.write_bytes(b'ignored?')
    with pytest.raises(ValueError):
        recovery.inspect(archive, **params)
    journal.unlink()
    alias = tmp_path / 'alias'
    alias.hardlink_to(archive / memory.DB)
    with pytest.raises(ValueError):
        recovery.inspect(archive, **params)
    alias.unlink()
    if sys.platform != 'win32':
        alias.symlink_to(archive, target_is_directory=True)
        with pytest.raises(ValueError):
            recovery.inspect(alias, **params)
    real_proof = recovery.proof
    def swap(folder, owner, work):
        (archive / memory.DB).write_bytes(b'synthetic replacement')
        return real_proof(folder, owner, work)
    monkeypatch.setattr(recovery, 'proof', swap)
    recovery.inspect(archive, **params, destination=new)
    assert read(new, owner) == read(home, owner)


def test_independent_audit_required_even_when_digest_matches(lab, tmp_path):
    home, _, owner = lab
    add(home, owner, 'label', 'reading')
    archive = tmp_path / 'snapshot'
    recovery.export(home, 'agent', archive)
    db = archive / memory.DB
    with closing(sqlite3.connect(db)) as conn, conn:
        assert conn.execute("UPDATE o3_mentions SET text_bytes=x'00'").rowcount == 1
    checksum = memory.checksum(db)
    (archive / 'sha256').write_text(checksum, encoding='ascii')
    forged = recovery.receipt(owner, 'compact', db.stat().st_size, checksum)
    with pytest.raises(memory.Unavailable):
        recovery.inspect(archive, **pin(dict(receipt=forged)), destination=tmp_path / 'target')
    assert not (tmp_path / 'target').exists()


def test_health_is_read_only_redacted_and_per_store(lab):
    home, _, owner = lab
    add(home, owner, 'label', 'reading')
    with closing(sqlite3.connect(local.store(home, 'agent') / memory.DB)) as db, db:
        db.execute('DELETE FROM o3_mentions')
    # A read-only WAL connection may create an empty WAL and shared memory.
    # Observe commits from a separate connection and pin the complete file inventory.
    watched = local.store(home, 'agent') / memory.DB
    with closing(sqlite3.connect(watched.as_uri() + '?mode=ro', uri=True)) as observer:
        version = observer.execute('PRAGMA data_version').fetchone()
        before = inventory(home)
        report = local_check.deployment(home)
        assert observer.execute('PRAGMA data_version').fetchone() == version
        assert inventory(home) == before
    assert report['status'] == report['agents']['agent']['status'] == 'unavailable'
    assert report['agents']['peer']['status'] == 'ok'
    assert 'North tank' not in memory.encode(report) and 'reading' not in memory.encode(report)
    key = home / 'keys/read-agent.key'
    key.write_bytes(b'0' * 64)
    assert local_check.deployment(home) == dict(status='unavailable', issue='key_inventory')


def test_cli_without_original_home(lab, tmp_path):
    home, _, owner = lab
    add(home, owner, 'label', 'reading')
    archive = tmp_path / 'archive'
    command = [sys.executable, '-IB', str(recovery.ROOT / 'scripts/local_recovery.py')]
    args = ['--archive', str(archive), '--agent', 'agent']
    receipt = json.loads(subprocess.check_output(command + ['export', '--home', str(home)] + args))
    home.rename(tmp_path / 'gone')
    for k, v in pin(receipt).items():
        if k != 'agent':
            args.extend(['--' + k.replace('_', '-'), str(v)])
    check = json.loads(subprocess.check_output(command + ['inspect'] + args))
    assert check['tip'] == check['published'] == 2
    target = tmp_path / 'fresh'
    subprocess.run(command + ['restore', '--destination', str(target)] + args, capture_output=True, check=True)
    report = subprocess.check_output([sys.executable, '-IB', str(recovery.ROOT / 'scripts/local_check.py'),
                                      '--home', str(target)])
    assert json.loads(report)['deployment']['agents']['agent']['events'] == 2
