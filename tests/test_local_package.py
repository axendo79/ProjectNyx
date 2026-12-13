"""Portable public source only. Tests never target an existing installation."""
import io
import json
import os
from pathlib import Path
import subprocess
import sys
from zipfile import ZIP_DEFLATED, ZipFile

import pytest

from scripts import local_package as kit


@pytest.fixture(scope='module')
def archive():
    commit = subprocess.check_output(['git', 'rev-parse', 'HEAD'], cwd=kit.ROOT).decode().strip()
    entries = kit.source(commit)
    data = kit.package(entries, commit)
    return commit, data, kit.sha256(data).hexdigest()


def command(directory, *args, ok=True):
    result = subprocess.run([sys.executable, '-IBS', str(kit.ROOT / 'scripts/local_package.py'), *args],
                            cwd=directory, capture_output=True, timeout=60)
    assert result.returncode == (0 if ok else 1), result.stderr
    reply = json.loads(result.stdout)
    if not ok:
        assert reply == {'status': 'unavailable'}
    return reply


def test_rebuild_and_run_clean(tmp_path, archive):
    commit, data, digest = archive
    work = tmp_path / 'pack α'
    work.mkdir()
    target = work / 'fresh'
    path = work / 'nyx.zip'
    built = command(work, 'build', '--commit', commit, '--archive', path)
    assert built['commit'] == commit and built['sha256'] == digest
    assert path.read_bytes() == data
    command(work, 'build', '--commit', commit, '--archive', path, ok=False)
    args = ['--archive', path, '--sha256', digest]
    assert command(work, 'inspect', *args) == built
    command(work, 'install', *args, '--target', target, ok=True)
    command(work, 'install', *args, '--target', target, ok=False)
    result = subprocess.run([sys.executable, '-IBS', str(target / 'scripts/local_check.py'), '--smoke'],
                            cwd=tmp_path, capture_output=True, timeout=120)
    assert result.returncode == 0, (result.stdout, result.stderr)
    assert json.loads(result.stdout)['smoke'] == {'3': True, '4': True}
    assert command(work, 'check', *args, '--target', target) == built
    assert sorted(f.relative_to(target).as_posix() for f in target.rglob('*') if f.is_file()) == kit.NAMES
    assert not any(f.suffix in ('.sqlite', '.db', '.key') for f in target.rglob('*'))
    assert (target / kit.INIT).read_bytes() == b''
    (target / 'extra').touch()
    command(work, 'check', *args, '--target', target, ok=False)
    (target / 'extra').unlink()
    schema = target / 'schema.sql'
    schema.write_bytes(b'')
    command(work, 'check', *args, '--target', target, ok=False)
    schema.unlink()
    command(work, 'check', *args, '--target', target, ok=False)
    command(work, 'install', *args, '--target', target, ok=False)


def test_pin_checked_before_open(tmp_path, archive, monkeypatch):
    _, data, digest = archive
    def forbidden(*args):
        pytest.fail('opened archive before checking digest')
    monkeypatch.setattr(kit, 'ZipFile', forbidden)
    with pytest.raises(ValueError):
        kit.verify(data[:-1], digest)
    path = tmp_path / 'wrong.zip'
    path.write_bytes(data)
    target = tmp_path / 'fresh'
    command(tmp_path, 'install', '--archive', path, '--sha256', '0' * 64, '--target', target, ok=False)
    assert not target.exists()


@pytest.mark.parametrize('variant', ['path', 'extra', 'missing', 'edit', 'compressed', 'trailing', 'link'])
def test_new_pin_does_not_override_inventory(tmp_path, archive, variant):
    _, data, digest = archive
    files = kit.verify(data, digest)
    buffer = io.BytesIO()
    with ZipFile(buffer, 'w') as z:
        for key, raw in files.items():
            if key == 'schema.sql':
                if variant == 'missing':
                    continue
                if variant == 'edit':
                    raw += b'changed'
                if variant == 'path':
                    key = '../outside'
            info = kit.ZipInfo(key)
            info.create_system = 3
            info.external_attr = (0o120600 if variant == 'link' else 0o100600) << 16
            z.writestr(info, raw, compress_type=ZIP_DEFLATED if variant == 'compressed' else 0)
        if variant == 'extra':
            z.writestr('payload.sqlite', b'')
    candidate = buffer.getvalue() + (b'junk' if variant == 'trailing' else b'')
    path = tmp_path / 'bad.zip'
    path.write_bytes(candidate)
    target = tmp_path / 'fresh'
    command(tmp_path, 'install', '--archive', path, '--sha256', kit.sha256(candidate).hexdigest(),
            '--target', target, ok=False)
    assert not target.exists() and not (tmp_path / 'outside').exists()


def test_no_ambient_files_or_live_home(tmp_path, archive):
    commit, data, digest = archive
    with pytest.raises(ValueError):
        kit.source('HEAD')
    with pytest.raises(ValueError):
        kit.package({'identity.json': b'private'}, commit)
    for key in ['nyx-local.json', 'identity.json', kit.MANIFEST]:
        parent = tmp_path / key.removesuffix('.json')
        parent.mkdir()
        (parent / key).touch()
        with pytest.raises(ValueError):
            kit.location(parent / 'nested', fresh=True)
    plain = tmp_path / 'plain'
    plain.write_bytes(data)
    os.link(plain, tmp_path / 'second')
    with pytest.raises(ValueError):
        kit.read(plain)
    for path in (Path('relative'), tmp_path / '..' / 'x'):
        with pytest.raises(ValueError):
            kit.location(path, fresh=True)
    assert len(kit.verify(data, digest)) == len(kit.FILES) + 2


@pytest.mark.parametrize('key', ['nyx-runtime.json', 'nyx-local.json', 'identity.json'])
@pytest.mark.parametrize('guard', ['bootstrap', 'service'])
def test_dangling_markers_block_nested_data(tmp_path, key, guard, monkeypatch):
    from scripts import local_memory
    marker = tmp_path / key
    if os.name == 'nt':
        # No developer mode or link privilege required. A directory entry can
        # be present while the target of a following stat is unavailable.
        marker.touch()
        original = Path.stat
        def unavailable(self, *, follow_symlinks=True):
            if self == marker and follow_symlinks:
                raise FileNotFoundError
            return original(self, follow_symlinks=follow_symlinks)
        monkeypatch.setattr(Path, 'stat', unavailable)
    else:
        marker.symlink_to(tmp_path / 'absent')
    check = kit.location if guard == 'bootstrap' else local_memory.location
    with pytest.raises(ValueError):
        check(tmp_path / 'nested', fresh=True)
    assert not (tmp_path / 'nested').exists()
