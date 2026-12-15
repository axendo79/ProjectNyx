"""One complete mapping per replay view, with the existing candidate checks."""
from contextlib import closing
from unittest.mock import patch

import pytest

from nyx import forward, writer
from scripts import agent_memory as memory, probe_agent_memory as fixture


@pytest.fixture(params=['3', '4'])
def log(tmp_path, request):
    home = tmp_path / 'trial'
    owner = memory.identity('one', request.param)
    memory.administer(home, owner, 'init')
    clock = [None]
    with closing(memory.Service(home, owner, 'survey', writable=True)) as service:
        with patch.object(writer, 'clock_now', lambda: clock[0]):
            rows, _ = fixture.populate(service, 1, False, True, clock)
    with memory.checked(home / memory.DB, owner) as (db, report, sources):
        yield (db, report, sources, request.param), rows


def test_mixed_history_traverses_once_and_does_not_cross_cutoffs(log, monkeypatch):
    args, rows = log
    query = dict(fixture.QUERY, scope='history')
    deps = {r['candidate_id']: [] for r in rows}
    live = memory.View(*args)
    full = memory.View(*args, as_of=args[2]['read-c0']['recorded_at'])
    early = memory.View(*args, as_of=args[2]['read-temp']['recorded_at'])
    original = forward.Snapshot.relations
    calls = []

    def record(snapshot):
        calls.append(snapshot.log_position)
        return original(snapshot)

    monkeypatch.setattr(forward.Snapshot, 'relations', record)
    assert full.recall(**dict(query, text='absent'))['returned'] == 0
    with pytest.raises(memory.Unavailable):
        full.candidate('absent')
    assert not calls
    assert full.recall(**query) == live.recall(**query)
    assert full.trace(dependencies=deps, include_sources=True) == live.trace(
        dependencies=deps, include_sources=True)
    assert full.recall(**dict(query, mode='prefix')) == live.recall(**dict(query, mode='prefix'))
    assert early.candidate('bad')['ending_relation'] is None
    assert early.recall(**query)['retained'] == 0
    assert full.candidate('bad')['ending_relation']['relation'] == 'corrected_by'
    assert calls == [full.position, early.position]
    assert args[0].in_transaction and args[0].total_changes == 0


@pytest.mark.parametrize('named_first', [True, False])
def test_no_mutable_alias_between_named_and_belief_results(log, named_first):
    args, _ = log
    view = memory.View(*args, as_of=args[2]['read-c0']['recorded_at'])

    def named():
        return view.candidate('bad')['ending_relation']

    def member():
        entries = view.candidates(dict(belief_id='b-pier'))['retained']
        return next(e['ending_relation'] for e in entries if e['candidate']['claim_candidate_id'] == 'bad')

    first, second = (named, member) if named_first else (member, named)
    first()['event_id'] = 'changed'
    assert second()['event_id'] == 'repair'
    live = memory.View(*args)
    match = next(m for _, m in live.lookup(fixture.CUE, 'exact', fixture.PROP, 'pier'))
    assert view.snapshot.candidate_sets('b-pier')['retained'] == live.candidates(match)['retained']


def test_failed_walk_does_not_publish_partial_results_or_skip_validation(log, monkeypatch):
    args, _ = log
    view = memory.View(*args, as_of=args[2]['read-c0']['recorded_at'])
    query = dict(fixture.QUERY, scope='history')
    with monkeypatch.context() as patcher:
        def interrupted(snapshot):
            raise ValueError('broken chain')
        patcher.setattr(forward.Snapshot, 'relations', interrupted)
        with pytest.raises(ValueError, match='broken chain'):
            view.recall(**query)
    assert view.candidate('bad')['ending_relation']['event_id'] == 'repair'
    original = forward.validate_ending
    seen = []

    def reject(candidate, relation):
        seen.append(candidate['claim_candidate_id'])
        if seen[-1] == 'temp':
            raise ValueError('invalid ending')
        original(candidate, relation)

    with monkeypatch.context() as patcher:
        patcher.setattr(forward, 'validate_ending', reject)
        with pytest.raises(ValueError, match='invalid ending'):
            view.recall(**query)
    assert 'temp' in seen and 'b-pier' not in view.details
    assert view.recall(**query) == memory.View(*args).recall(**query)
