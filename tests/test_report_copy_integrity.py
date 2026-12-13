"""ADR 0031 release and retained request copies on disposable stores."""
from contextlib import closing
from pathlib import Path
import shutil

import pytest

from nyx import integrity, report_backup, report_importer
from test_report_admission import deployment
from test_report_importer import REVISION
from test_report_policy import REPOSITORY, ROOT


def capture(conn, target):
    return report_backup.backup_bundle(conn, target, projector_version='2',
                                       software_revision=REVISION, policy_revision=REVISION)


def restore(bundle, target):
    return report_backup.restore_bundle(bundle, target, repositories={REPOSITORY: ROOT},
                                        projector_version='2')


@pytest.fixture
def empty_bundle(tmp_path):
    with closing(deployment(tmp_path).open_writer(create=True, indexed_projectors=set())) as conn:
        return capture(conn, tmp_path / 'bundle')


def test_nested_backup_refuses_before_creating_anything(tmp_path, monkeypatch):
    with closing(deployment(tmp_path).open_writer(create=True, indexed_projectors=set())) as conn:
        inputs = report_importer.imports_dir(conn)
        # Guard the test itself against recursive copying on a regression.
        monkeypatch.setattr(shutil, 'copytree', lambda *a, **kw: pytest.fail('nested copy started'))
        with pytest.raises(ValueError, match='outside'):
            capture(conn, inputs / 'backup')
        assert not inputs.exists()


def test_missing_empty_request_directory_refuses_before_store_creation(tmp_path, empty_bundle):
    (empty_bundle / 'imports').rmdir()
    with pytest.raises(integrity.IntegrityError, match='imports'):
        restore(empty_bundle, tmp_path / 'out')
    assert not list(tmp_path.glob('out*'))


@pytest.mark.parametrize('suffix', ['-wal', '-shm', '-journal'])
def test_restore_requires_fresh_sqlite_companions(tmp_path, empty_bundle, suffix):
    companion = tmp_path / ('out' + suffix)
    companion.write_bytes(b'reserve')
    with pytest.raises(FileExistsError):
        restore(empty_bundle, tmp_path / 'out')
    assert list(tmp_path.glob('out*')) == [companion]
    assert companion.read_bytes() == b'reserve'


def test_restore_validates_isolated_copy(tmp_path, empty_bundle, monkeypatch):
    copy = shutil.copytree

    def incomplete(src, dst, *args, **kwargs):
        result = copy(src, dst, *args, **kwargs)
        if src == empty_bundle:
            (Path(dst) / 'imports' / 'extra').write_bytes(b'unlisted')
        return result

    monkeypatch.setattr(shutil, 'copytree', incomplete)
    with pytest.raises(integrity.IntegrityError, match='inventory'):
        restore(empty_bundle, tmp_path / 'out')
    assert not list(tmp_path.glob('out*'))


def test_restore_uses_checked_copy_for_all_outputs(tmp_path, empty_bundle, monkeypatch):
    copy = shutil.copytree

    def once(src, dst, *args, **kwargs):
        if isinstance(src, Path) and src.parent == empty_bundle:
            pytest.fail('read the original again after validation')
        return copy(src, dst, *args, **kwargs)

    monkeypatch.setattr(shutil, 'copytree', once)
    restore(empty_bundle, tmp_path / 'out')
    assert (tmp_path / 'out.imports' / 'bundle.json').read_bytes() == (empty_bundle / 'bundle.json').read_bytes()


def test_invalid_digest_is_a_bundle_integrity_error(tmp_path, empty_bundle):
    import json

    manifest = empty_bundle / 'bundle.json'
    metadata = json.loads(manifest.read_bytes())
    metadata['files']['store.sqlite3'] = None
    manifest.write_text(json.dumps(metadata), encoding='utf-8')
    with pytest.raises(integrity.IntegrityError, match='hash mismatch'):
        restore(empty_bundle, tmp_path / 'out')
    assert not list(tmp_path.glob('out*'))


@pytest.mark.parametrize('operation', ['backup', 'restore'])
def test_reserved_destination_refused_before_resolution(tmp_path, monkeypatch, operation):
    target = tmp_path / 'reserved'
    redirect = tmp_path / 'redirect'
    try:
        target.symlink_to(redirect, target_is_directory=operation == 'backup')
    except OSError:
        # Windows can require a privilege to create a link.
        original, resolve = Path.is_symlink, Path.resolve
        monkeypatch.setattr(Path, 'is_symlink', lambda p: p == target or original(p))
        monkeypatch.setattr(Path, 'resolve', lambda p, *a, **kw:
                            redirect if p == target else resolve(p, *a, **kw))
    with closing(deployment(tmp_path).open_writer(create=True, indexed_projectors=set())) as conn:
        if operation == 'restore':
            bundle = capture(conn, tmp_path / 'archive')
            with pytest.raises(FileExistsError):
                restore(bundle, target)
        else:
            with pytest.raises(FileExistsError):
                capture(conn, target)
    assert not redirect.exists()
