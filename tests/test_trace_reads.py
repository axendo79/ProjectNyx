"""NEW live trace cost and equivalence controls on ordinary verified reads."""
from contextlib import contextmanager
import weakref

import pytest

from nyx import storage
from scripts import agent_memory as memory
from test_replay_relation_work import log


@contextmanager
def observe(db):
    statements = []
    db.set_trace_callback(statements.append)
    try:
        yield statements
    finally:
        db.set_trace_callback(None)


def reads(log, table):
    return [s for s in log if 'FROM ' + table + ' ' in s]


def test_one_published_inventory_preserves_each_candidate_check(log, monkeypatch):
    args, rows = log
    db, _, sources, version = args
    ids = sorted(row['candidate_id'] for row in rows)
    options = dict(dependencies={key: [] for key in ids}, signals={'temp': 'weakened'}, include_sources=True)
    expected = {key: storage.read_claim_candidate_details(db, key, version) for key in ids}
    seen = []
    direct = storage._candidate_details

    def check(conn, snapshot, candidate_id, projector_version, **kwargs):
        seen.append((candidate_id, projector_version))
        return direct(conn, snapshot, candidate_id, projector_version, **kwargs)

    monkeypatch.setattr(storage, '_candidate_details', check)
    view = memory.View(*args)
    db.execute('SAVEPOINT caller')
    try:
        with observe(db) as sql:
            result = view.trace(**options)
        assert result['complete'] and result['evidence'] == expected
        assert seen == [(key, version) for key in ids]
        assert len(reads(sql, 'candidate_relations')) == len(ids)
        assert len(reads(sql, 'committed_roots')) == 1
        loads = reads(sql, 'committed_nodes')
        assert loads and len(loads) == len(set(loads))
        with observe(db) as warm:
            assert view.trace(**options) == result
        assert not warm and view.snapshot is None
        historical = memory.View(*args, as_of=sources['read-c0']['recorded_at'])
        with observe(db) as sql:
            assert historical.trace(**options) == result
        assert not reads(sql, 'committed_roots')
    finally:
        db.execute('ROLLBACK TO caller')
        db.execute('RELEASE caller')
    assert db.in_transaction and db.total_changes == 0


def test_negative_lookups_share_only_the_current_trace(log):
    args, _ = log
    db = args[0]
    missing = [f'absent{i:02d}' for i in range(64)]
    view = memory.View(*args)
    with observe(db) as sql:
        assert view.trace(dependencies={})['complete']
    assert not sql
    with observe(db) as sql:
        result = view.trace(dependencies=dict.fromkeys(missing, []))
    assert result['missing'] == missing and not result['complete'] and result['evidence'] == {}
    assert len(reads(sql, 'committed_roots')) == 1 and not reads(sql, 'candidate_relations')
    with observe(db) as sql:
        assert view.trace(dependencies={'bad': []})['complete']
    assert len(reads(sql, 'committed_roots')) == 1
    assert db.in_transaction and db.total_changes == 0


@pytest.mark.parametrize('interrupt', [True, False])
def test_release_scoped_loaders_on_success_and_failure(log, monkeypatch, interrupt):
    args, _ = log
    db = args[0]
    refs = []
    original = storage._candidate_details

    def checked(conn, snapshot, cid, version, **kwargs):
        loader = snapshot.roots['claim_candidates'].loader
        if refs:
            assert refs[0]() is loader
        refs.append(weakref.ref(loader))
        if interrupt and cid == 'temp':
            raise ValueError('synthetic read interruption')
        return original(conn, snapshot, cid, version, **kwargs)

    monkeypatch.setattr(storage, '_candidate_details', checked)
    view = memory.View(*args)
    deps = {'temp': ['bad']}
    if interrupt:
        with pytest.raises(ValueError, match='synthetic read interruption'):
            view.trace(dependencies=deps)
        assert 'temp' not in view.named
    else:
        assert view.trace(dependencies=deps)['complete']
    assert len(refs) == 2 and all(ref() is None for ref in refs)
    assert view.snapshot is view._trace_snapshot is None and db.in_transaction and db.total_changes == 0
    monkeypatch.setattr(storage, '_candidate_details', original)
    assert view.trace(dependencies=deps) == memory.View(*args).trace(dependencies=deps)


def test_interruption_during_scope_registration_cannot_expose_a_closed_loader(log, monkeypatch):
    args, _ = log
    view = memory.View(*args)
    query = {'bad': [], 'temp': ['bad']}

    class Interrupted(memory.ExitStack):
        def callback(self, register, *args, **kwargs):
            if register is setattr:
                raise KeyboardInterrupt('stop at cleanup registration')
            return super().callback(register, *args, **kwargs)

    with monkeypatch.context() as patch:
        patch.setattr(memory, 'ExitStack', Interrupted)
        with pytest.raises(KeyboardInterrupt):
            view.trace(dependencies=query)
    assert view._trace_snapshot is None
    assert view.trace(dependencies=query) == memory.View(*args).trace(dependencies=query)
    assert args[0].in_transaction and args[0].total_changes == 0
