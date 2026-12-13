"""Projection 3/4 candidate index parity. Each mutation uses a disposable copy."""
from contextlib import closing
import sqlite3

import pytest

from nyx import committed, discovery, hashing, merkle, storage
from scripts import agent_demo, agent_memory as client, verify_store


@pytest.fixture(scope='module', params=['3', '4'])
def published(tmp_path_factory, request):
    selected = request.param
    home = tmp_path_factory.mktemp('candidate') / 'source'
    owner = client.identity('synthetic', selected)
    client.administer(home, owner, 'init')
    entries = agent_demo.submissions()
    entries['fix']['payload']['claim']['value'] = 1
    entries['other']['payload']['claims'][0]['value'] = None
    entries['reading']['payload']['claims'][0]['value'] = {'é': [-0.0, False]}
    with closing(client.Service(home, owner, 'writer', writable=True)) as service:
        for entry in entries.values():
            assert service.handle(client.encode(entry))['status'] == 'ok'
    path = home / client.DB
    assert verify_store.verify_discovery(path, projector_version=selected)['ok']
    return path, selected


def test_valid_null_and_genuine_missing_id(published, monkeypatch):
    path, selected = published
    with closing(storage.open_readonly(path)) as reader:
        reader.autocommit = True
        # Indexed reads may resolve the containing header and one membership path.
        monkeypatch.setattr(merkle, 'items', lambda *args: pytest.fail('scanned an entire collection'))
        for cid, value in [('first', {'é': [-0.0, False]}), ('second', None), ('revised', 1)]:
            candidate = storage.read_claim_candidate(reader, cid, selected)
            assert hashing.canonical_json(candidate['value']) == hashing.canonical_json(value)
            assert storage.read_claim_candidate_details(reader, cid, selected)['candidate'] == candidate
            assert hashing.canonical_json(storage.read_claim_candidate_value(reader, cid, selected)) == (
                hashing.canonical_json(value))
        assert storage.read_claim_candidate(reader, 'absent', selected) is None
        assert storage.read_claim_candidate_details(reader, 'absent', selected) is None
        with pytest.raises(KeyError, match='unknown ClaimCandidate'):
            storage.read_claim_candidate_value(reader, 'absent', selected)
        assert not reader.in_transaction and reader.total_changes == 0


def substitute(path, published, cid, damage):
    source, selected = published
    with closing(storage.open_readonly(source)) as src, closing(sqlite3.connect(path)) as db:
        src.backup(db)
        db.execute('BEGIN')
        snapshot = storage._read_snapshot(db, selected)
        candidate = snapshot.record('claim_candidates', cid)
        variants = dict(null=None, empty={}, array=[], wrong_id=dict(candidate, claim_candidate_id='alien'),
                        wrong_belief=dict(candidate, belief_id='alien'),
                        missing_value={k: v for k, v in candidate.items() if k != 'value'},
                        invalid_endings=dict(candidate, superseding_events={}),
                        boolean=dict(candidate, value=True), floating=dict(candidate, value=1.0),
                        nested=dict(candidate, value={'é': [-0.0, 0]}),
                        signed_zero=dict(candidate, value={'é': [0.0, False]}))
        changed = variants[damage]
        if damage in ('boolean', 'floating', 'nested', 'signed_zero'):
            assert changed == candidate
            assert hashing.canonical_json(changed) != hashing.canonical_json(candidate)
        nodes = {}
        tree = merkle.put(snapshot.roots['claim_candidates'], cid, changed, nodes)
        db.executemany('INSERT OR IGNORE INTO committed_nodes VALUES (?,?,?)',
                       [(selected, digest, raw) for digest, raw in nodes.items()])
        assert db.execute("UPDATE committed_roots SET root_hash=? WHERE projector_version=? "
                          "AND kind='claim_candidates'", (merkle.digest(tree), selected)).rowcount == 1
        db.commit()


@pytest.mark.parametrize('cid,damage', [('revised', k) for k in
    ('null', 'empty', 'array', 'wrong_id', 'wrong_belief', 'missing_value', 'invalid_endings',
     'boolean', 'floating')] + [('first', k) for k in ('wrong_id', 'nested', 'signed_zero')])
def test_exact_identity_across_both_indexes(published, tmp_path, cid, damage):
    _, selected = published
    path = tmp_path / 'changed'
    substitute(path, published, cid, damage)
    with closing(storage.open_readonly(path)) as reader:
        reader.autocommit = True
        handle = discovery.list_beliefs(reader, subject_id='tank',
                                        projector_version=selected)['items'][0]['handle']
        for caller in (False, True):
            if caller:
                reader.execute('SAVEPOINT kept')
            calls = [lambda: storage.read_candidate_sets(reader, 'temperature', selected),
                     lambda: discovery.read_details(reader, handle=handle, projector_version=selected),
                     lambda: storage.read_claim_candidate(reader, cid, selected),
                     lambda: storage.read_claim_candidate_value(reader, cid, selected),
                     lambda: storage.read_claim_candidate_details(reader, cid, selected)]
            for read in calls:
                with pytest.raises(ValueError, match='^belief candidate differs from indexed candidate$'):
                    read()
                assert reader.in_transaction is caller
            if caller:
                reader.execute('ROLLBACK TO kept')
                reader.execute('RELEASE kept')
        assert reader.total_changes == 0
    assert not verify_store.verify_discovery(path, projector_version=selected)['ok']


@pytest.mark.parametrize('variant', ['renamed', 'alias', 'swapped'])
def test_local_collection_keys_checked_before_canonical_set(published, tmp_path, variant):
    source, selected = published
    path = tmp_path / 'damaged'
    with closing(storage.open_readonly(source)) as src, closing(sqlite3.connect(path)) as db:
        handle = discovery.list_beliefs(src, subject_id='tank', projector_version=selected)['items'][0]['handle']
        src.backup(db)
        db.execute('BEGIN')
        snap = storage._read_snapshot(db, selected)
        links = snap.collection_trees('temperature')
        tree, nodes = links['claim_candidates'], {}
        live = merkle.get(tree, 'revised')
        if variant == 'swapped':
            old = merkle.get(tree, 'first')
            tree = merkle.put(merkle.put(tree, 'revised', old, nodes), 'first', live, nodes)
        else:
            if variant == 'renamed':
                tree = merkle.delete(tree, 'revised', nodes)
            tree = merkle.put(tree, 'extra', live, nodes)
        links['claim_candidates'] = tree
        header = snap.header('temperature')
        header['collection_roots']['claim_candidates'] = merkle.digest(tree)
        header['result_root'] = committed.result_root(header['collection_roots'])
        changed = merkle.put(snap.roots['beliefs'], 'temperature', header, nodes, links=links)
        db.executemany('INSERT OR IGNORE INTO committed_nodes VALUES (?,?,?)',
                       [(selected, digest, raw) for digest, raw in nodes.items()])
        assert db.execute("UPDATE committed_roots SET root_hash=? WHERE projector_version=? "
                          "AND kind='beliefs'", (merkle.digest(changed), selected)).rowcount == 1
        db.commit()

    with closing(storage.open_readonly(path)) as reader:
        for check in [lambda: storage.read_candidate_sets(reader, 'temperature', selected),
                      lambda: discovery.read_details(reader, handle=handle, projector_version=selected)]:
            with pytest.raises(ValueError, match='belief candidate differs from indexed candidate'):
                check()
            assert not reader.in_transaction
        if variant != 'alias':
            with pytest.raises(ValueError, match='belief candidate differs from indexed candidate'):
                storage.read_claim_candidate_details(reader, 'revised', selected)
        assert reader.total_changes == 0
    assert not verify_store.verify_discovery(path, projector_version=selected)['ok']
