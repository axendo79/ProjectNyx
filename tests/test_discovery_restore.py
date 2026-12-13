"""NEW ADR 0037 A9. Restore a public report bundle without touching its bytes."""
from contextlib import closing

import pytest

from nyx import discovery_index, discovery, integrity, report_backup, report_importer, storage
from test_report_admission import AS_OF, deployment
from test_report_importer import PATH, REVISION
from test_report_policy import REPOSITORY, ROOT
from scripts.verify_store import verify_discovery


@pytest.mark.parametrize('damaged', [False, True])
def test_managed_copy_checks_index_against_replay(tmp_path, damaged):
    owner = deployment(tmp_path)
    with closing(owner.open_writer(create=True, indexed_projectors={'2'})) as db:
        discovery_index.reconcile(db, as_of=AS_OF)
        report_importer.prepare_import(db, REPOSITORY, REVISION, [PATH], 'one', projector_version='2')
        report_importer.resume_import(db, 'one', projector_version='2')
        if damaged:
            with db:
                assert db.execute('UPDATE o3_mentions SET text_bytes=?', (b'wrong',)).rowcount == 1
        bundle = report_backup.backup_bundle(db, tmp_path / 'bundle', projector_version='2',
                                             software_revision=REVISION, policy_revision=REVISION)
    def inventory():
        return {file.relative_to(bundle): file.read_bytes() for file in bundle.rglob('*') if file.is_file()}
    before = inventory()
    destination = tmp_path / 'restored'
    def restore():
        return report_backup.restore_bundle(bundle, destination, repositories={REPOSITORY: ROOT},
                                            projector_version='2')
    if damaged:
        with pytest.raises(integrity.IntegrityError, match='discovery'):
            restore()
        assert not destination.exists()
    else:
        restored = restore()
        assert verify_discovery(destination, projector_version='2')['ok']
        with closing(storage.open_readonly(destination)) as reader:
            page = discovery.list_mentions(reader, projector_version='2')
            assert page['returned_count'] == 1
        with closing(restored.open_writer(indexed_projectors={'2'})) as writer:
            discovery_index.reconcile(writer, as_of=AS_OF)
        with closing(storage.open_readonly(destination)) as reader:
            assert discovery.list_mentions(reader, projector_version='2') == page
    assert inventory() == before
