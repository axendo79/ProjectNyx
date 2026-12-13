"""NEW independent review regressions for ADR 0036 S6, V3, V4 and V7."""
from contextlib import closing
import sqlite3

import pytest

from nyx import discovery_index, integrity, report_backup, report_importer, storage, writer
from nyx.report_policy import ReportDeployment
from scripts.verify_store import verify_discovery, verify_store
from schema_fixtures import schema_five
from test_event_integrity import entries
from test_reducer_boundary import T2
from test_report_admission import AS_OF
from test_report_importer import PATH, REVISION
from test_report_policy import REPOSITORY, ROOT
from test_store_transition import tool
from test_strict_writer import strict_request


@pytest.mark.parametrize('version', ['2', '3', '4'])
@pytest.mark.parametrize('operation', ['append', 'publish', 'rebuild'])
def test_schema_six_writes_require_the_configured_owner(tmp_path, version, operation):
    path = tmp_path / 'db'
    with closing(storage.init_db(path, create=True, indexed_projectors={version})) as owner:
        discovery_index.reconcile(owner, as_of=T2)
        pair = entries('2')[0]
        if version == '4':
            pair = writer.assign_strict(strict_request(pair), T2, None, projector_version='4')
        if operation != 'append':
            storage.safe_append_event(owner, *pair, version)
        before = tuple(owner.iterdump())
        with closing(sqlite3.connect(path)) as other:
            with pytest.raises(RuntimeError, match='schema 6 owner'):
                if operation == 'append':
                    storage.safe_append_event(other, *pair, version)
                elif operation == 'publish':
                    storage.materialize_pending(other, T2, version)
                else:
                    storage.rebuild_projection(other, T2, version)
            assert not other.in_transaction and other.total_changes == 0
        assert tuple(owner.iterdump()) == before
        assert verify_discovery(path, projector_version=version)['ok']


@pytest.mark.parametrize('published', [False, True])
def test_verifier_requires_strict_text_even_when_bytes_decode(tmp_path, published):
    path = tmp_path / 'db'
    with closing(storage.init_db(path, create=True, indexed_projectors={'4'}, clock=lambda: T2)) as db:
        discovery_index.reconcile(db, as_of=T2)
        storage.append_submission(db, strict_request(entries('2')[0]), '4')
        if published:
            storage.materialize_pending(db, T2, '4')
        assert verify_discovery(path, projector_version='4')['ok']
        with db:
            db.execute('UPDATE payloads SET ciphertext=CAST(ciphertext AS BLOB)')
        with pytest.raises(integrity.IntegrityError):
            storage.read_raw_events(db, projector_version='4')
        for audit in (verify_store(path, '4'), verify_discovery(path, projector_version='4')):
            assert not audit['ok']
            assert any(f['check'] == 'payload_hash' for f in audit['failures'])


@pytest.mark.parametrize('inside', ['bundle', 'imports'])
def test_strict_copy_never_outputs_inside_managed_inputs(tmp_path, inside):
    source = tmp_path / 'source'
    schema_five(source).close()
    repos = {REPOSITORY: ROOT}
    deployment = ReportDeployment(source, ROOT / 'config', repositories=repos)
    with closing(deployment.open_writer(clock=lambda: AS_OF)) as db:
        report_importer.prepare_import(db, REPOSITORY, REVISION, [PATH], 'one', projector_version='2')
        report_importer.resume_import(db, 'one', projector_version='2')
        bundle = report_backup.backup_bundle(db, tmp_path / 'bundle', projector_version='2',
                                             software_revision=REVISION, policy_revision=REVISION)
    script = tool()
    inputs = (bundle, script.imports_of(source))
    target = (bundle if inside == "bundle" else script.imports_of(source)) / 'copy.db'
    before = source.read_bytes(), [script.tree_hashes(d) for d in inputs]
    with pytest.raises(ValueError, match='managed input'):
        script.transition_strict_copy(source, target, projector_version='4', reference='2',
                                      report_bundle=bundle, repositories=repos)
    assert before == (source.read_bytes(), [script.tree_hashes(d) for d in inputs])
    report_backup.restore_bundle(bundle, tmp_path / 'restored', repositories=repos, projector_version='2')
