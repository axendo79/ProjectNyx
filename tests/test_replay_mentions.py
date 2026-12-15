"""Historical mention work stays in the one validated replay that produced it."""
from contextlib import closing
from unittest.mock import patch

import pytest

from nyx import committed
from scripts import agent_memory as memory, probe_disagreement as fixture

NAMES = ['é%_🌊', 'e\u0301%_🌊', 'É%_🌊', '%_🌊', '%_🌊X']
QUERY = dict(mode='exact', text=fixture.CUE, property_id='signal',
             max_bytes=2048, max_items=3, scope='history')


@pytest.fixture(params=['3', '4'])
def history(tmp_path, request):
    home = tmp_path / 'lab'
    owner = memory.identity('survey', request.param)
    memory.administer(home, owner, 'init')
    with patch.object(memory.writer, 'clock_now', return_value=fixture.EARLY) as clock:
        with closing(memory.Service(home, owner, 'morning', writable=True)) as service:
            for stamp, entry in fixture.requests(len(NAMES), False):
                clock.return_value = stamp
                subject, = entry['entity_refs']
                if entry['event_type'] == 'entity_mention_recorded' and subject.startswith('site-'):
                    entry['payload']['text'] = NAMES[int(subject.split('-')[1])]
                service.handle(memory.encode(entry))
    with memory.checked(home / memory.DB, owner) as args:
        yield (*args, request.param)


def count_reads(monkeypatch):
    reads = []
    original = committed.Snapshot.records

    def read(snapshot, kind):
        result = original(snapshot, kind)
        if kind == 'mentions':
            reads.append((snapshot.log_position, len(result)))
        return result

    monkeypatch.setattr(committed.Snapshot, 'records', read)
    return reads


def test_mixed_replay_selectors_and_tied_cutoffs(history, monkeypatch):
    live = memory.View(*history)
    early = memory.View(*history, as_of=fixture.EARLY)
    late = memory.View(*history, as_of=fixture.LATE)
    reads = count_reads(monkeypatch)
    queries = [QUERY, dict(QUERY, mode='prefix'), dict(QUERY, subject_id='empty'),
               dict(QUERY, property_id='other'), dict(QUERY, text='%_🌊', mode='prefix'),
               *(dict(QUERY, text=name) for name in NAMES)]
    actual = late.batch(queries)
    assert actual == [live.recall(**q) for q in queries]
    assert actual[0]['mentions'] == 3 and actual[0]['retained'] == 2
    assert actual[1]['mentions'] == 4 and actual[2]['mentions'] == 1
    assert actual[2]['returned'] == actual[3]['returned'] == 0
    assert actual[4]['mentions'] == 2
    assert all(a['returned'] == a['mentions'] == 1 for a in actual[5:])
    exact, prefix = early.batch(queries[:2])
    assert exact['retained'] == 0 and prefix['mentions'] == 4
    assert late.recall(**QUERY) == actual[0]
    assert reads == [(23, 9), (21, 9)]
    # Two different selector entries should not alias mutable mention rows.
    first = late.matches[fixture.CUE, 'exact', 'signal', None][0][0]
    second = late.matches[fixture.CUE, 'prefix', 'signal', None][0][0]
    assert first == second and first is not second
    assert history[0].in_transaction and not history[0].total_changes


def test_lookup_edits_and_invalid_scope_cannot_pollute_another_selector(history, monkeypatch):
    view = memory.View(*history, as_of=fixture.LATE)
    reads = count_reads(monkeypatch)
    with pytest.raises(memory.Unavailable, match='unknown_scope'):
        view.recall(**dict(QUERY, subject_id='absent'))
    assert not reads
    row, header = next(view.lookup(fixture.CUE, 'exact', 'signal', None))
    saved = row.copy(), header.copy()
    row.clear()
    header.clear()
    assert next(view.lookup(fixture.CUE, 'prefix', 'signal', None)) == saved
    with pytest.raises(memory.Unavailable, match='unknown_scope'):
        view.recall(**dict(QUERY, subject_id='absent'))
    assert view.recall(**QUERY) == memory.View(*history).recall(**QUERY)


def test_refuse_interrupted_inventory_and_retry_all_rows(history, monkeypatch):
    view = memory.View(*history, as_of=fixture.EARLY)
    original = committed.Snapshot.records

    def broken(snapshot, kind):
        rows = original(snapshot, kind)
        if kind == 'mentions':
            del next(reversed(rows.values()))['text']
        return rows

    with monkeypatch.context() as changed:
        changed.setattr(committed.Snapshot, 'records', broken)
        with pytest.raises(KeyError, match='text'):
            view.batch([QUERY, dict(QUERY, mode='prefix')])
    assert not view.matches
    assert view.recall(**QUERY)['mentions'] == 3


def test_release_unmatched_mentions_after_success_failure_and_single_miss(history, monkeypatch):
    view = memory.View(*history, as_of=fixture.LATE)
    reads = count_reads(monkeypatch)
    miss = dict(QUERY, text='absent')
    assert not view.recall(**miss)['returned']
    assert not view.batch([dict(miss, text='absent2')])[0]['returned']
    assert len(reads) == 2
    with pytest.raises(memory.Unavailable, match='unknown_scope'):
        view.batch([QUERY, dict(QUERY, subject_id='absent')])
    assert len(reads) == 3
    queries = [dict(QUERY, mode='prefix'), dict(QUERY, property_id='different')]
    assert len(view.batch(queries)) == 2 and len(reads) == 4
    assert not view.recall(**dict(miss, text='fresh'))['returned']
    assert len(reads) == 5
