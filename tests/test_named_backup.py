"""Preflight a stopped home's archive on private copies, independently of live state."""
from contextlib import closing
import json
from pathlib import Path
import sqlite3
import subprocess
import sys
from unittest.mock import patch

import pytest

from nyx import discovery_index, storage, writer
from scripts import agent_demo, agent_memory as memory, local_memory as local, local_recovery as recovery


@pytest.fixture(params=['3', '4'])
def lab(tmp_path, request):
    home = tmp_path / 'home'
    config = local.initialize(home, {'one': request.param, 'peer': '3'}, 'compact')
    owner = memory.identity('one', request.param)
    with patch.object(writer, 'clock_now', return_value='2026-11-10T03:00:00Z'):
        with closing(memory.Service(local.store(home, 'one'), owner, 'morning', writable=True)) as client:
            events = agent_demo.submissions()
            client.handle(memory.encode(events['label']))
            with patch.object(storage, 'materialize_pending', side_effect=RuntimeError):
                with pytest.raises(RuntimeError):
                    client.handle(memory.encode(events['reading']))
    with local.exclusive(home):
        receipt = local.offline(home, config, 'backup', 'one', 'day')
    copy = local.backup_path(home, 'one', 'day', create=False)
    return home, copy, receipt['sha256']


def inventory(root):
    return {str(p.relative_to(root)): memory.checksum(p) for p in root.rglob('*') if p.is_file()}


def cli(home, *args, ok=False, name='day', agent='one', size=8*1024*1024):
    result = subprocess.run([sys.executable, '-IBS', recovery.__file__, 'check-backup',
                             '--home', str(home), '--agent', agent, '--name', name,
                             '--max-db-bytes', str(size), *args], capture_output=True, timeout=30)
    assert result.returncode == (0 if ok else 1) and not result.stderr
    obj = json.loads(result.stdout)
    if not ok:
        assert obj == local.failure('unavailable')
    return obj


def test_check_exact_copy_including_tied_pending_prefix(lab):
    home, archive, expected = lab
    size = (archive / memory.DB).stat().st_size
    original = inventory(home)
    for pinned in (True, False):
        args = ['--expected-sha256', expected] if pinned else ['--internal-only']
        result = cli(home, *args, ok=True, size=size)
        assert result == dict(status='ok', tip=2, published=1, stale=True,
                              expected_sha256_checked=pinned, db_bytes=size)
    cli(home, '--internal-only', size=size-1)
    cli(home, '--expected-sha256', '0'*64)
    cli(home, '--internal-only', name='../day')
    cli(home, '--internal-only', agent='peer')
    with local.exclusive(home):
        cli(home, '--internal-only')
    assert inventory(home) == original


def test_last_file_interruption_and_fresh_label(lab, monkeypatch, tmp_path):
    home, _, _ = lab
    config = local.load(home)
    archive = local.backup_path(home, 'one', 'lost', create=True)
    write = Path.write_bytes

    def interrupted(path, data):
        if path == archive / memory.META:
            raise OSError('simulated interruption')
        return write(path, data)

    with monkeypatch.context() as fake, local.exclusive(home):
        fake.setattr(Path, 'write_bytes', interrupted)
        with pytest.raises(OSError, match='simulated'):
            local.offline(home, config, 'backup', 'one', 'lost')
    partial = inventory(archive)
    assert set(partial) == {memory.DB, 'sha256'}
    assert (archive / 'sha256').read_text() == partial[memory.DB]
    cli(home, '--internal-only', name='lost')
    with local.exclusive(home):
        assert local.offline(home, config, 'verify', 'one')['status'] == 'ok'
        with pytest.raises(ValueError):
            local.offline(home, config, 'backup', 'one', 'lost')
        receipt = local.offline(home, config, 'backup', 'one', 'again')
    cli(home, '--expected-sha256', receipt['sha256'], ok=True, name='again')
    with local.exclusive(home):
        local.offline(home, config, 'restore', 'one', 'again', tmp_path / 'restored')
    assert inventory(archive) == partial


def test_only_private_sql_and_explicit_trust_mode(lab, monkeypatch):
    home, archive, expected = lab
    before = inventory(home)
    seen = []
    original = storage.open_readonly

    def observe(path, *args, **kwargs):
        assert not Path(path).resolve().is_relative_to(home.resolve())
        seen.append(path)
        return original(path, *args, **kwargs)

    monkeypatch.setattr(storage, 'open_readonly', observe)
    args = dict(home=home, agent='one', name='day', max_db_bytes=8*1024*1024)
    for fields in ({}, dict(internal_only=1), dict(internal_only=True, expected_sha256=expected),
                   dict(expected_sha256='f'*64), dict(internal_only=True, max_db_bytes=True)):
        with pytest.raises(ValueError):
            recovery.check_backup(**dict(args, **fields))
    assert not seen
    assert recovery.check_backup(**args, expected_sha256=expected)['stale']
    assert seen and all(not Path(p).exists() for p in seen)
    assert inventory(home) == before


def test_valid_digest_cannot_replace_reconstruction(lab):
    home, archive, _ = lab
    path = archive / memory.DB
    with closing(sqlite3.connect(path)) as conn:
        assert conn.execute('DELETE FROM o3_mentions').rowcount == 1
        conn.commit()
    digest = memory.checksum(path)
    (archive / 'sha256').write_bytes(digest.encode())
    before = inventory(home)
    cli(home, '--internal-only')
    cli(home, '--expected-sha256', digest)
    assert inventory(home) == before


def test_no_reports_from_bad_inventory_or_failed_restore_proof(lab, monkeypatch):
    home, archive, expected = lab
    def interrupted(*args):
        raise RuntimeError('stop')

    with monkeypatch.context() as fake:
        fake.setattr(discovery_index, 'check_report_restore', interrupted)
        with pytest.raises(RuntimeError, match='stop'):
            recovery.check_backup(home, 'one', 'day', max_db_bytes=8*1024*1024, expected_sha256=expected)
    (archive / 'unexpected').write_text('private')
    cli(home, '--internal-only')


def test_empty_archive_needs_no_live_store(tmp_path):
    home = tmp_path / 'home'
    config = local.initialize(home, {'one': '4'}, 'compact')
    with local.exclusive(home):
        saved = local.offline(home, config, 'backup', 'one', 'day')
    local.store(home, 'one').rename(tmp_path / 'absent')
    before = inventory(home)
    result = cli(home, '--expected-sha256', saved['sha256'], ok=True)
    assert result['published'] == result['tip'] == 0 and not result['stale']
    assert inventory(home) == before


def restore(home, destination, expected):
    return recovery.restore_backup(home, 'one', 'day', destination,
                                   max_db_bytes=8*1024*1024, expected_sha256=expected)


def test_changed_label_after_check_refuses_different_image(lab, tmp_path):
    home, archive, expected = lab
    cli(home, '--expected-sha256', expected, ok=True)
    with local.exclusive(home) as config:
        local.offline(home, config, 'recover', 'one')
        new_receipt = local.offline(home, config, 'backup', 'one', 'next')
        assert new_receipt['sha256'] != expected
        archive.rename(archive.with_name('copy-original'))
        local.backup_path(home, 'one', 'next', create=False).rename(archive)
    # Both real copies are internally valid, with different published prefixes.
    result = cli(home, '--internal-only', ok=True)
    assert not result['stale'] and result['published'] == 2
    before = inventory(home)
    destination = tmp_path / 'new'
    with pytest.raises(ValueError):
        restore(home, destination, expected)
    assert not destination.exists()
    assert inventory(home) == before


def test_restore_exact_image_with_fresh_keys_and_stale_prefix(lab, tmp_path, monkeypatch):
    home, archive, expected = lab
    destination = tmp_path / 'new'
    original = inventory(home)
    old = local.load(home)
    initialize = local.initialize
    paths = []

    def install(*args, **kwargs):
        staged = kwargs['archive']
        paths.append(staged)
        assert not staged.resolve().is_relative_to(home.resolve())
        assert inventory(staged) == inventory(archive)
        return initialize(*args, **kwargs)

    monkeypatch.setattr(local, 'initialize', install)
    result = restore(home, destination, expected)
    assert result['restored'] and result['expected_sha256_checked']
    assert result['tip'] == 2 and result['published'] == 1 and result['stale']
    assert len(paths) == 1 and not paths[0].exists()
    config = local.load(destination)
    assert config['operator'] != old['operator'] and config['profile'] == old['profile']
    assert set(config['agents']) == {'one'}
    for k in ('write', 'read'):
        assert config['agents']['one'][k] != old['agents']['one'][k]
    owner = memory.identity('one', old['agents']['one']['projector_version'])
    with closing(memory.Service(local.store(destination, 'one'), owner, 'morning', writable=True)) as client:
        retry = client.handle(memory.encode(agent_demo.submissions()['reading']))
        assert retry['retry'] and retry['publication']['stale']
    assert inventory(home) == original
    after = inventory(destination)
    with pytest.raises(ValueError):
        restore(home, destination, expected)
    assert inventory(destination) == after


def test_restore_requires_external_digest_and_new_sibling(lab, tmp_path):
    home, _, expected = lab
    out = tmp_path / 'new'
    for digest in ('0'*64, None, '', True):
        with pytest.raises(ValueError):
            restore(home, out, digest)
        assert not out.exists()
    with pytest.raises(ValueError):
        restore(home, home / 'child', expected)
    assert not (home / 'child').exists()
    command = [sys.executable, '-IBS', recovery.__file__, 'restore-backup',
               '--home', str(home), '--agent', 'one', '--name', 'day',
               '--max-db-bytes', str(8*1024*1024), '--destination', str(out)]
    refused = subprocess.run(command + ['--expected-sha256', '0'*64], capture_output=True, timeout=30)
    assert refused.returncode == 1 and json.loads(refused.stdout) == local.failure('unavailable')
    assert not refused.stderr and not out.exists()
    for extra in ([], ['--internal-only']):
        refused = subprocess.run(command + extra, capture_output=True, timeout=30)
        assert refused.returncode == 2 and not out.exists()
    ok = subprocess.run(command + ['--expected-sha256', expected], capture_output=True, timeout=30, check=True)
    assert json.loads(ok.stdout)['restored'] and not ok.stderr
    assert expected.encode() not in ok.stdout and str(out).encode() not in ok.stdout
