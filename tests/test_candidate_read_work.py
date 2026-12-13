"""Same transaction, full candidate and relation checks, one lazy snapshot per set."""
from contextlib import closing

import pytest

from nyx import discovery, discovery_index, hashing, merkle, projection, raw_projection, storage
from scripts import probe_candidate_reads as probe, verify_store
from test_forward_reads import transition_log
from test_reducer_boundary import decoded, T2
from test_strict_writer import strict_request


@pytest.fixture(params=['3', '4'])
def fixture(tmp_path, request):
    selected = request.param
    path = tmp_path / 'store'
    with closing(storage.init_db(path, create=True, indexed_projectors={selected})) as db:
        discovery_index.reconcile(db, as_of=T2)
        yield db, path, selected


def publish(db, selected, pair, *, pending=False):
    if selected == '4':
        raw = storage.append_submission(db, strict_request(pair), '4')
    else:
        storage.safe_append_event(db, *pair, '3')
        raw = pair
    if not pending:
        assert storage.materialize_pending(db, T2, selected) == 1
    return raw


def test_every_prefix_and_named_reads(fixture):
    db, path, selected = fixture
    history = []
    for pair in transition_log():
        history.append(publish(db, selected, pair))
        expected = (projection.project_snapshot(decoded(history), T2, '3') if selected == '3'
                    else raw_projection.project_snapshot(history, as_of=T2, projector_version='4'))
        result = storage.read_candidate_sets(db, 'b-a', selected)
        assert hashing.canonical_json(result) == hashing.canonical_json(expected.candidate_sets('b-a'))
        if result is not None:
            for entry in result['retained'] + [dict(candidate=c, ending_relation=None) for c in result['live']]:
                cid = entry['candidate']['claim_candidate_id']
                assert storage.read_claim_candidate_details(db, cid, selected) == entry
        assert storage.read_candidate_sets(db, 'missing', selected) is None
        assert storage.read_claim_candidate_details(db, 'missing', selected) is None
        assert not db.in_transaction
    assert verify_store.verify_discovery(path, projector_version=selected)['ok']


def test_transaction_local_read_work(fixture):
    db, path, selected = fixture
    for pair in transition_log()[:-1]:
        publish(db, selected, pair)
    with closing(storage.open_readonly(path)) as reader:
        reader.autocommit = True
        def read():
            return storage.read_candidate_sets(reader, 'b-a', selected)
        expected, cost = probe.traced(reader, read)
        assert len(expected['live']) == 1 and len(expected['retained']) == 2
        assert cost['relations'] == 3
        assert cost['roots'] == 1
        assert cost['node_reads'] == cost['distinct_nodes']
        assert not reader.in_transaction and reader.total_changes == 0
        handle = discovery.list_beliefs(reader, subject_id='s-a', projector_version=selected)['items'][0]['handle']
        def detail():
            return discovery.read_details(reader, handle=handle, projector_version=selected)
        got, trace = probe.traced(reader, detail)
        assert trace['relations'] == 3 and trace['roots'] == 1
        assert trace['node_reads'] == trace['distinct_nodes']
        assert {k: got[k] for k in expected} == expected
        # The belief and both partitions must remain separately editable.
        before = hashing.canonical_json(got['belief'])
        got['live'][0]['supporting_events'].append('caller')
        got['retained'][0]['candidate']['superseding_events'].clear()
        assert hashing.canonical_json(got['belief']) == before
        assert not reader.in_transaction and reader.total_changes == 0
        got['live'][0]['value'] = 'caller edit'
        assert all(c['value'] != 'caller edit' for c in got['belief']['claim_candidates'])
        assert read() == expected
        reader.execute('SAVEPOINT caller')
        assert read() == expected
        publish(db, selected, transition_log()[-1], pending=True)
        assert not detail()['stale']
        with closing(storage.open_readonly(path)) as other:
            assert discovery.read_details(other, handle=handle, projector_version=selected)['stale']
        storage.materialize_pending(db, T2, selected)
        assert read() == expected
        reader.execute('ROLLBACK TO caller')
        reader.execute('RELEASE caller')
        assert detail()['status'] == 'restart_required'
        assert not read()['live'] and not reader.in_transaction


@pytest.mark.parametrize('damage', ['missing', 'changed', 'extra', 'events', 'substitute'])
def test_no_cached_success_after_damage_and_no_released_savepoint(fixture, damage):
    db, path, selected = fixture
    for pair in transition_log()[:-1]:
        publish(db, selected, pair)
    with closing(storage.open_readonly(path)) as reader:
        reader.autocommit = True
        assert storage.read_candidate_sets(reader, 'b-a', selected)['live']
        with db:
            if damage == 'missing':
                assert db.execute("DELETE FROM candidate_relations WHERE target_candidate_id='c-next'").rowcount == 1
            elif damage == 'changed':
                assert db.execute("UPDATE candidate_relations SET log_position=2 "
                                  "WHERE target_candidate_id='c-next'").rowcount == 1
            elif damage == 'extra':
                db.execute("INSERT INTO candidate_relations VALUES (?,'c-final','e-4','expired_at',4)", (selected,))
            elif damage == 'events':
                assert db.execute("DELETE FROM committed_nodes WHERE node_hash IN ("
                                  "SELECT root_hash FROM committed_roots WHERE kind='events')").rowcount == 1
            else:
                db.execute('BEGIN')
                snapshot = storage._read_snapshot(db, selected)
                record = snapshot.record('claim_candidates', 'c-next')
                written = {}
                tree = merkle.put(snapshot.roots['claim_candidates'], 'c-next',
                                  dict(record, value='substituted'), written)
                db.executemany('INSERT INTO committed_nodes VALUES (?,?,?)',
                               [(selected, digest, raw) for digest, raw in written.items()])
                assert db.execute("UPDATE committed_roots SET root_hash=? WHERE kind='claim_candidates'",
                                  (merkle.digest(tree),)).rowcount == 1
        message = {'events': 'missing committed node', 'substitute': 'differs from indexed'}.get(damage, 'relation')
        for caller in (False, True):
            if caller:
                reader.execute('SAVEPOINT kept')
            with pytest.raises(ValueError, match=message):
                storage.read_candidate_sets(reader, 'b-a', selected)
            assert reader.in_transaction is caller
            if caller:
                reader.execute('ROLLBACK TO kept')
                reader.execute('RELEASE kept')
        assert reader.total_changes == 0
    assert not verify_store.verify_discovery(path, projector_version=selected)['ok']


@pytest.mark.parametrize('cid,ending', [('c-final', None), ('c-a', 'replaced_by'),
                                        ('c-next', 'corrected_by'), ('c-final', 'expired_at')])
@pytest.mark.parametrize('damage', ['absent', 'null'])
def test_belief_references_missing_indexed_candidate(fixture, cid, ending, damage):
    db, path, selected = fixture
    history = transition_log()
    for pair in (history if ending == 'expired_at' else history[:-1]):
        publish(db, selected, pair)
    detail = storage.read_claim_candidate_details(db, cid, selected)
    assert (detail['ending_relation'] or {}).get('relation') == ending
    with closing(storage.open_readonly(path)) as source:
        handle = discovery.list_beliefs(source, subject_id='s-a', projector_version=selected)['items'][0]['handle']
    # Change only the global candidate index. Preserve the belief and all relations.
    with db:
        db.execute('BEGIN')
        root = storage._read_snapshot(db, selected).roots['claim_candidates']
        written = {}
        tree = (merkle.delete(root, cid, written) if damage == 'absent'
                else merkle.put(root, cid, None, written))
        assert (merkle.get_leaf(tree, cid) is None) == (damage == 'absent')
        db.executemany('INSERT OR IGNORE INTO committed_nodes VALUES (?,?,?)',
                       [(selected, digest, raw) for digest, raw in written.items()])
        assert db.execute("UPDATE committed_roots SET root_hash=? WHERE kind='claim_candidates' "
                          "AND projector_version=?", (merkle.digest(tree), selected)).rowcount == 1

    with closing(storage.open_readonly(path)) as reader:
        reader.autocommit = True
        for caller in (False, True):
            if caller:
                reader.execute('SAVEPOINT kept')
            assert storage.read_claim_candidate_details(reader, 'missing', selected) is None
            with pytest.raises(KeyError):
                storage.read_claim_candidate_value(reader, 'missing', selected)
            for read in (lambda: storage.read_candidate_sets(reader, 'b-a', selected),
                         lambda: discovery.read_details(reader, handle=handle, projector_version=selected)):
                with pytest.raises(ValueError, match='^belief candidate differs from indexed candidate$'):
                    read()
                assert reader.in_transaction is caller
            if caller:
                reader.execute('ROLLBACK TO kept')
                reader.execute('RELEASE kept')
        assert reader.total_changes == 0
    assert not verify_store.verify_discovery(path, projector_version=selected)['ok']
