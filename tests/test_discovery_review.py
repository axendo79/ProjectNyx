"""NEW independent review regressions for ADR 0037 O7, O8, O10 and O11."""
from contextlib import closing
import json

import pytest

from nyx import discovery, discovery_index, events, integrity, merkle, report_backup, report_importer, storage
from scripts.verify_store import verify_discovery, verify_store
from test_forward_correction import append, correction, initial_log
from test_reducer_boundary import T2, event
from test_report_admission import AS_OF, deployment
from test_report_importer import OLDER, PATH, REVISION
from test_report_policy import REPOSITORY, ROOT


@pytest.mark.parametrize('damage', ['roots', 'orphan', 'drop', 'wrong_columns', 'wrong_table'])
def test_genesis_audit_agrees_with_live_availability(tmp_path, damage):
    path = tmp_path / 'store'
    with closing(storage.init_db(path, create=True, indexed_projectors={'4'})) as db:
        discovery_index.reconcile(db, as_of=T2)
        assert verify_discovery(path, projector_version='4')['ok']
        with db:
            if damage == 'roots':
                for kind in ('beliefs', 'entities', 'mentions', 'entity_links', 'claim_candidates',
                             'events', 'current_beliefs'):
                    db.execute("INSERT INTO committed_roots VALUES ('4',?,?)", (kind, merkle.EMPTY))
            elif damage == 'orphan':
                db.execute("INSERT INTO projected_mentions VALUES ('4','orphan','{}')")
            else:
                db.execute('DROP INDEX idx_o3_mentions_text')
                if damage == 'wrong_columns':
                    db.execute('CREATE INDEX idx_o3_mentions_text ON o3_mentions(event_id)')
                elif damage == 'wrong_table':
                    db.execute('CREATE INDEX idx_o3_mentions_text ON o3_subjects(event_id)')
        assert not verify_discovery(path, projector_version='4')['ok']
        with closing(storage.open_readonly(path)) as reader:
            result = discovery.list_mentions(reader, projector_version='4')
            assert result['status'] == 'unavailable' and 'items' not in result


def test_unpublished_transition_cannot_mask_projection_corruption(tmp_path):
    path = tmp_path / 'store'
    log = initial_log()
    with closing(storage.init_db(path, create=True, indexed_projectors={'2','3'})) as db:
        discovery_index.reconcile(db, as_of=T2)
        for pair in log:
            append(db, pair)
            storage.materialize_pending(db, T2, '2')
        append(db, event(events.CORRECTION_APPENDED, correction(['c-A']), 3, log[-1]))
        assert verify_discovery(path, projector_version='2')['ok']
        with db:
            assert db.execute("UPDATE committed_roots SET root_hash=? "
                              "WHERE projector_version='2' AND kind='mentions'", (merkle.EMPTY,)).rowcount == 1
        for audit in (verify_discovery(path, projector_version='2'), verify_store(path, '2')):
            assert not audit['ok']
            assert any('mentions' in f['location'] for f in audit['failures'])


@pytest.mark.parametrize('damage', ['nested', 'mentions2', 'mentions4', 'header', 'extra_relation', 'clean'])
def test_restore_preflights_bundle_and_all_paired_projections(tmp_path, damage):
    owner = deployment(tmp_path)
    with closing(owner.open_writer(create=True, indexed_projectors={'2', '4'})) as db:
        discovery_index.reconcile(db, as_of=AS_OF)
        report_importer.prepare_import(db, REPOSITORY, REVISION, [PATH], 'one', projector_version='2')
        report_importer.resume_import(db, 'one', projector_version='2')
        discovery_index.reconcile(db, as_of=AS_OF)
        with db:
            if damage.startswith('mentions'):
                assert db.execute("UPDATE committed_roots SET root_hash=? "
                                  "WHERE projector_version=? AND kind='mentions'",
                                  (merkle.EMPTY, damage[-1])).rowcount == 1
            elif damage == 'header':
                db.execute("DELETE FROM projected_beliefs WHERE projector_version='4'")
            elif damage == 'extra_relation':
                db.execute("INSERT INTO candidate_relations VALUES ('4','unknown','event','expired_at',1)")
        bundle = report_backup.backup_bundle(db, tmp_path / 'bundle', projector_version='2',
                                             software_revision=REVISION, policy_revision=REVISION)

    def inventory():
        return {file.relative_to(bundle): file.read_bytes() for file in bundle.rglob('*') if file.is_file()}

    before = inventory()
    dest = (bundle if damage == 'nested' else tmp_path) / 'restored'

    def restore():
        return report_backup.restore_bundle(bundle, dest, repositories={REPOSITORY: ROOT}, projector_version='2')

    if damage == 'clean':
        restore()
        for version in ('2','4'):
            assert verify_discovery(dest, projector_version=version)['ok']
    elif damage == 'nested':
        with pytest.raises(ValueError, match='outside'):
            restore()
    else:
        with pytest.raises(integrity.IntegrityError, match='discovery'):
            restore()
    if damage != 'clean':
        assert not dest.exists()
        assert not dest.with_name(dest.name + '.imports').exists()
        assert not dest.with_name(dest.name + '.policy').exists()
    assert inventory() == before


@pytest.mark.parametrize('damaged_version', [None, '2', '4'])
def test_restore_requires_superseded_lineage_even_with_healthy_current_roots(tmp_path, damaged_version):
    owner = deployment(tmp_path)
    with closing(owner.open_writer(create=True, clock=lambda: AS_OF, indexed_projectors={'2','4'})) as db:
        discovery_index.reconcile(db, as_of=AS_OF)
        for revision, evaluation in [(OLDER, AS_OF), (REVISION, '2026-10-06T12:00:00Z')]:
            report_importer.prepare_import(db, REPOSITORY, revision, [PATH], revision, projector_version='2')
            report_importer.resume_import(db, revision, projector_version='2')
            storage.materialize_pending(db, evaluation, '4')
        if damaged_version:
            current = {json.loads(raw)['view_version_hash'] for raw, in db.execute(
                'SELECT content FROM projected_beliefs WHERE projector_version=?', (damaged_version,))}
            prior = next(key for key, raw in db.execute(
                'SELECT node_hash, content FROM committed_nodes WHERE projector_version=?', (damaged_version,))
                if isinstance(header := json.loads(raw).get('value'), dict)
                and 'collection_roots' in header and header['view_version_hash'] not in current)
            with db:
                assert db.execute('DELETE FROM committed_nodes WHERE projector_version=? AND node_hash=?',
                                  (damaged_version, prior)).rowcount == 1
            assert not verify_discovery(owner.store, projector_version=damaged_version)['ok']
        bundle = report_backup.backup_bundle(db, tmp_path / 'bundle', projector_version='2',
                                             software_revision=REVISION, policy_revision=REVISION)

    def inventory():
        return {file.relative_to(bundle): file.read_bytes() for file in bundle.rglob('*') if file.is_file()}

    before = inventory()
    dest = tmp_path / 'restored'
    if damaged_version:
        with pytest.raises(integrity.IntegrityError, match='discovery'):
            report_backup.restore_bundle(bundle, dest, repositories={REPOSITORY: ROOT}, projector_version='2')
        assert not any(tmp_path.glob('restored*'))
    else:
        report_backup.restore_bundle(bundle, dest, repositories={REPOSITORY: ROOT}, projector_version='2')
        for version in ('2', '4'):
            assert verify_discovery(dest, projector_version=version)['ok']
    assert inventory() == before
